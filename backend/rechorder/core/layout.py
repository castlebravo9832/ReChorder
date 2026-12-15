"""Reconstruct PDF reading order without discarding the original extraction.

Layout is deliberately independent of Song/slide schemas. Every input span remains
addressable, including excluded music and credits. No learned runtime is required.
"""

import re
from statistics import median
from typing import NamedTuple

from rechorder.core.documents import (
    LayoutAnalysis,
    LayoutLink,
    SourceDocument,
    SourceLine,
    TextSpan,
)


def box(item: SourceLine | TextSpan) -> tuple[float, float, float, float]:
    assert item.bbox is not None
    return item.bbox


class Gutter(NamedTuple):
    x: float
    top: float
    bottom: float


def page_gutter(groups: list[list[tuple[SourceLine, int]]], width: float) -> Gutter | None:
    """Find a continuous vertical gap between overlapping blocks of readable text."""
    runs = []
    for group in groups:
        spans = sorted((row.spans[i] for row, i in group), key=lambda span: box(span)[0])
        chunks: list[list[TextSpan]] = []
        for span in spans:
            if not chunks or box(span)[0] - box(chunks[-1][-1])[2] > 1.6 * (span.size or 10):
                chunks.append([])
            chunks[-1].append(span)
        for chunk in chunks:
            # Isolated chord symbols and widely spaced chord grids give weak evidence.
            if re.search(r"[^\W\d_]{3}", "".join(s.text for s in chunk)):
                runs.append(
                    (box(chunk[0])[0], max(box(s)[2] for s in chunk), chunk[0].baseline or 0)
                )
    # A full-width title or credit can bridge both columns. Check its height
    # against the actual column bodies after locating candidate gaps.
    intervals = sorted((x, right) for x, right, _ in runs if right - x < width * 0.52)
    edge = 0.0
    candidates = []
    for x, right in intervals:
        if x - edge >= max(12, width * 0.025) and edge > 0:
            middle = (edge + x) / 2
            if width * 0.22 < middle < width * 0.78:
                candidates.append((x - edge, middle))
        edge = max(edge, right)
    for _, middle in sorted(candidates, reverse=True):
        left_y = {y for x, right, y in runs if right < middle}
        right_y = {y for x, right, y in runs if x > middle}
        if len(left_y) < 3 or len(right_y) < 3:
            continue
        top = max(min(left_y), min(right_y))
        bottom = min(max(left_y), max(right_y))
        if (
            sum(top <= y <= bottom for y in left_y) >= 2
            and sum(top <= y <= bottom for y in right_y) >= 2
            and not any(x < middle < right and top <= y <= bottom for x, right, y in runs)
        ):
            return Gutter(middle, top, bottom)
    return None


def reconstruct_pdf(document: SourceDocument, *, songselect: bool = False) -> SourceDocument:
    if document.source_type != "pdf" or document.layout:
        return document
    if not any(s.baseline is not None for r in document.lines for s in r.spans):
        return document
    layout = LayoutAnalysis(
        route="songselect" if songselect else "generic-pdf",
        songselect_recovery=songselect,
        source_lines=[r.model_copy(deep=True) for r in document.lines],
    )
    result = []
    for page in dict.fromkeys(r.page for r in document.lines):
        originals = [r for r in document.lines if r.page == page]
        groups: list[list[tuple[SourceLine, int]]] = []
        for source in originals:
            for index, span in enumerate(source.spans):
                if not span.text.strip() or span.baseline is None or span.bbox is None:
                    continue
                # Italic performance annotations can sit on a lyric baseline.
                role = bool(songselect and re.search("italic|oblique", span.font or "", re.I))
                group = next(
                    (
                        g
                        for g in groups
                        if abs((g[0][0].spans[g[0][1]].baseline or 0) - span.baseline) <= 2.2
                        and bool(
                            songselect
                            and re.search("italic|oblique", g[0][0].spans[g[0][1]].font or "", re.I)
                        )
                        == role
                    ),
                    None,
                )
                if group is None:
                    groups.append([(source, index)])
                else:
                    group.append((source, index))
        width = next((r.page_width for r in originals if r.page_width), 600)
        gutter = page_gutter(groups, width)
        rows: list[SourceLine] = []
        for group in groups:
            group.sort(key=lambda pair: box(pair[0].spans[pair[1]])[0])
            pieces: list[list[tuple[SourceLine, int]]] = [[]]
            for pair in group:
                if pieces[-1]:
                    previous = pieces[-1][-1]
                    end = box(previous[0].spans[previous[1]])[2]
                    start_x = box(pair[0].spans[pair[1]])[0]
                    if start_x - end > 48 or (gutter is not None and end < gutter.x < start_x):
                        pieces.append([])
                pieces[-1].append(pair)
            for piece in pieces:
                first = piece[0][0]
                row = SourceLine(
                    id=f"layout-{page}-{len(rows)}",
                    text="",
                    page=page,
                    page_width=first.page_width,
                    page_height=first.page_height,
                )
                for source, index in piece:
                    span = source.spans[index].model_copy(deep=True)
                    if row.spans:
                        prior = row.spans[-1]
                        if (
                            box(span)[0] - box(prior)[2] > (span.size or 10) * 0.22
                            and not row.text.endswith(" ")
                            and not span.text.startswith(" ")
                        ):
                            row.text += " "
                    start = len(row.text)
                    layout.links.append(
                        LayoutLink(
                            line_id=row.id,
                            start=start,
                            end=start + len(span.text),
                            source_id=source.id,
                            source_start=span.start_column,
                            source_end=span.start_column + len(span.text),
                        )
                    )
                    span.start_column = start
                    row.text += span.text
                    row.spans.append(span)
                row.bbox = (
                    min(box(s)[0] for s in row.spans),
                    min(box(s)[1] for s in row.spans),
                    max(box(s)[2] for s in row.spans),
                    max(box(s)[3] for s in row.spans),
                )
                rows.append(row)
        # Evidence without reconstructable spans must also survive projection.
        covered = {link.source_id for link in layout.links}
        rows.extend(
            r.model_copy(deep=True) for r in originals if r.text.strip() and r.id not in covered
        )
        body = [
            r
            for r in rows
            if r.bbox
            and r.page_height
            and 0.12 < r.bbox[1] / r.page_height < 0.9
            and len(r.text.strip()) > 15
            and max((s.size or 0 for s in r.spans), default=10) >= 9
        ]
        margins: list[list[float]] = []
        for r in sorted(body, key=lambda r: box(r)[0]):
            x = box(r)[0]
            if margins and abs(x - median(margins[-1])) <= 18:
                margins[-1].append(x)
            else:
                margins.append([x])
        major = sorted(
            (g for g in margins if len(g) >= max(4, len(body) * 0.15)), key=len, reverse=True
        )[:2]
        centers = sorted(median(g) for g in major)
        cut = (
            sum(centers) / 2
            if len(centers) == 2 and centers[1] - centers[0] > width * 0.25
            else None
        )
        if gutter is not None:
            cut = gutter.x
        for r in rows:
            col = 0
            if cut is not None and r.bbox and r.page_height:
                y = r.bbox[1] / r.page_height
                col = int(r.bbox[0] > cut)
                baseline = next((s.baseline for s in r.spans if s.baseline is not None), r.bbox[1])
                spanning = gutter is not None and r.bbox[0] < cut < r.bbox[2]
                if (y < 0.12 or spanning) and (gutter is None or baseline < gutter.top):
                    col = -1
                elif (y > 0.91 or spanning) and (gutter is None or baseline > gutter.bottom):
                    col = 2
            r.region = f"page-{page}-column-{col}"
        rows.sort(
            key=lambda r: (
                int((r.region or "column-0").split("column-")[-1]),
                median(
                    [s.baseline for s in r.spans if s.baseline is not None]
                    or [(r.bbox or (0, 0, 0, 0))[1]]
                ),
                (r.bbox or (0, 0, 0, 0))[0],
            )
        )
        result.extend(rows)
        result.extend(r.model_copy(deep=True) for r in originals if not r.text.strip())
    # Preserve warnings and leave the original object untouched.
    return document.model_copy(update={"lines": result, "layout": layout}, deep=True)
