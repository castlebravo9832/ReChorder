"""Review evidence specific to positioned SongSelect exports."""

import re

from rechorder.core.documents import ProcessingReport, ReviewLine, SourceLine
from rechorder.core.text_rules import chord_only

UNMAPPED_GLYPH = re.compile(r"\x00|\ufffd|\(cid:\d+\)|[\ue000-\uf8ff]")
SPLIT_BASS = re.compile(r"(?<=\S)\s+(?=/[A-G][#b♯♭]?(?:[\s)]|$))")
ENDING = re.compile(r"\(\s*[12]\.\s*\)")
CHORD_VARIANT = re.compile(r"\(\s*(?:traditional|alternat(?:e|ive))\s+chords\s*\)", re.I)
CHORD_EXTENSION = re.compile(r"(?:(?:sus|add|maj|min)|[\d#b♯♭()+\s])+", re.I)
# SongSelect prints this contracted word with an engraved syllable separator.
ELIDED_SYLLABLE = re.compile(r"(?<=\bev)\s+-\s+(?=['’]ry\b)", re.I)


def same_lyric_baseline(left: SourceLine, right: SourceLine) -> bool:
    if (
        not left.bbox
        or not right.bbox
        or not right.page_width
        or not left.spans
        or not right.spans
        or left.page != right.page
        or not left.region
        or left.region != right.region
    ):
        return False
    tail, head = left.spans[-1], right.spans[0]
    return bool(
        tail.font
        and tail.font == head.font
        and tail.baseline is not None
        and head.baseline is not None
        and abs(tail.baseline - head.baseline) <= 1.0
        and 48 <= right.bbox[0] - left.bbox[2] <= right.page_width * 0.22
    )


def parallel_heading_edges(report: ProcessingReport) -> dict[int, list[float]]:
    """Veto joins into a sparse column that the page gutter detector missed."""
    sources = {row.id: row for row in report.document.lines}
    headings = [sources[row.source_id] for row in report.lines if row.category == "heading"]
    edges: dict[int, list[float]] = {}
    for left, right in zip(headings, headings[1:], strict=False):
        if (
            left.page is not None
            and left.page == right.page
            and left.region == right.region
            and left.bbox
            and right.bbox
            and right.page_width
            and abs(left.bbox[1] - right.bbox[1]) <= 2.2
            and right.bbox[0] - left.bbox[0] >= right.page_width * 0.25
        ):
            edges.setdefault(left.page, []).append(right.bbox[0])
    return edges


def _chord_grid(text: str) -> bool:
    chord_text = SPLIT_BASS.sub("", text.replace("°", "dim"))
    return text not in {"A", "I", "Am"} and (
        chord_only(chord_text) or chord_only(re.sub(r"[()]", " ", chord_text))
    )


def recover_songselect_rows(report: ProcessingReport, title: str) -> None:
    sources = {row.id: row for row in report.document.lines}
    title_pattern = re.escape(title.strip())
    running_title = re.compile(rf"{title_pattern}(?:\s*\([^()]+\))?\s*[-–—]\s*(\d+)", re.I)
    lyric_grids = {
        row.id
        for row in report.lines
        if row.category == "lyrics"
        and not (
            (choice := report.overrides.get(row.id))
            and (choice.category is not None or choice.text is not None)
        )
        and _chord_grid(row.original.strip())
    }
    chord_sources = [
        sources[row.source_id]
        for row in report.lines
        if row.category == "chords" or row.id in lyric_grids
    ]

    for index, row in enumerate(report.lines):
        override = report.overrides.get(row.id)
        if override and (override.category is not None or override.text is not None):
            continue
        previous = report.lines[index - 1] if index else None
        source = sources[row.source_id]
        bounds = source.bbox
        text = row.original.strip()
        reason = ""
        if row.category == "lyrics":
            extension = (
                CHORD_EXTENSION.fullmatch(text)
                and any(ch.isalpha() for ch in text)
                and bounds is not None
                and any(
                    chord.page == source.page
                    and chord.region == source.region
                    and chord.bbox
                    and abs(chord.bbox[1] - bounds[1]) <= 6
                    and chord.bbox[0] - 6 <= bounds[0] <= chord.bbox[2] + 6
                    for chord in chord_sources
                )
            )
            page_match = running_title.fullmatch(text)
            if row.id in lyric_grids or extension:
                row.category = "chords"
                reason = "SongSelect recovered a chord grid or detached chord extension"
            elif (
                page_match
                and source.page
                and source.page > 1
                and page_match[1] == str(source.page)
                and bounds
                and source.page_height
                and bounds[1] < source.page_height * 0.15
            ):
                row.category = "furniture"
                reason = "SongSelect excluded a matching running title and page number"
        elif (
            row.category == "direction"
            and "Possible performance direction; confirm" in row.reasons
            and previous is not None
            and previous.category == "chords"
            and len(re.findall(r"[^\W\d_]+", text)) >= 4
        ):
            above = sources[previous.source_id]
            if (
                bounds
                and above.bbox
                and source.page == above.page
                and source.region == above.region
                and 5 <= bounds[1] - above.bbox[1] <= 20
                and abs(bounds[0] - above.bbox[0]) < 8
            ):
                row.category = "lyrics"
                reason = "SongSelect recovered a likely sung line aligned below its chords"
        if reason:
            row.needs_review = True
            row.reasons.append(reason)


def flag_songselect_review(report: ProcessingReport) -> None:
    sources = {row.id: row for row in report.document.lines}
    last_lyric: SourceLine | None = None

    def flag(row: ReviewLine, reason: str) -> None:
        if not row.accepted:
            row.needs_review = True
            row.reasons.append(reason)

    for row in report.lines:
        source = sources[row.source_id]
        text = row.text.strip()
        if row.category == "lyrics":
            if UNMAPPED_GLYPH.search(row.original):
                flag(row, "PDF text contains an unmapped glyph. Compare with the printed word")
            if (
                last_lyric
                and source.id != last_lyric.id
                and source.page == last_lyric.page
                and source.region == last_lyric.region
                and source.bbox
                and last_lyric.bbox
                and abs(source.bbox[1] - last_lyric.bbox[1]) <= 2.2
                and source.bbox[0] - last_lyric.bbox[2] >= 48
                and not any("Joined same-baseline" in change for change in row.changes)
            ):
                flag(row, "Two lyric fragments share a baseline. Check whether they form one line")
            last_lyric = source
        elif row.category == "heading":
            last_lyric = None
        elif row.category in {"chords", "direction"} and ENDING.search(row.original):
            flag(row, "Numbered ending. Check which pass of the section uses the following lyrics")
        elif row.category == "direction" and CHORD_VARIANT.fullmatch(text):
            flag(row, "Alternate chord version. Check where this version starts in the arrangement")
