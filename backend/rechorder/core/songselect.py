"""Conservative parser for manually imported SongSelect exports, not retrieval."""

import re

from rechorder.core.chart_navigation import review_navigation
from rechorder.core.documents import BlockOverride, Category, SourceDocument
from rechorder.core.layout import reconstruct_pdf
from rechorder.core.models import Song
from rechorder.core.processing import (
    MUSICAL_METADATA,
    fragments,
    pdf_chord_headings,
    process_document,
)
from rechorder.core.text_rules import FOOTER, chord_only, heading, strip_inline

CCLI_SONG = re.compile(r"\bCCLI\s+Song\s*(?:No\.?\s*)?[#:]?\s*(\d{1,10})\b", re.I)
BRAND = re.compile(r"songselect|ccli\.com|for use solely|all rights reserved", re.I)


def songselect_format(document: SourceDocument) -> str | None:
    full = "\n".join(row.text for row in document.lines)
    if not CCLI_SONG.search(full) or not BRAND.search(full):
        return None
    music_font = re.compile(r"bravura|maestro|opus|emmentaler|finale|music", re.I)
    if any(music_font.search(span.font or "") for row in document.lines for span in row.spans):
        return "music-score"
    if any("lyric body may require OCR" in warning for warning in document.warnings):
        return "needs-ocr"
    if any(
        chord_only(row.text) or re.search(r"\[[A-G](?:#|b|m|sus|add|maj|\d|/|\])", row.text)
        for row in document.lines
    ):
        return "chord-chart"
    return "lyrics-sheet"


def parse_songselect(document: SourceDocument, original_text: str) -> Song | None:
    chart_format = songselect_format(document)
    if chart_format == "music-score":
        raise ValueError(
            "This SongSelect document appears to contain staff notation. Import its lyrics-sheet or chord-chart export instead."
        )
    if chart_format == "needs-ocr":
        return None
    full = "\n".join(row.text for row in document.lines)
    numbers = set(CCLI_SONG.findall(full))
    if len(numbers) != 1 or not BRAND.search(full):
        return None
    document = reconstruct_pdf(document, songselect=True)
    rows = document.lines
    chord_headings = pdf_chord_headings(document)
    headings = [
        i
        for i, row in enumerate(rows)
        if any(heading(strip_inline(raw)) for _, _, raw in fragments(row))
        and row.id not in chord_headings
        and not (document.layout and row.text.strip() in {"C", "B", "A", "Am"})
    ]
    if not headings:
        return None
    # Legacy evidence without baselines cannot use the new column reconstruction.
    body = rows[headings[0] :]
    for left, right in zip(body, body[1:], strict=False):
        if (
            document.layout is None
            and left.bbox
            and right.bbox
            and left.page == right.page
            and abs(left.bbox[1] - right.bbox[1]) < 3
            and abs(left.bbox[0] - right.bbox[0]) > (left.page_width or 600) * 0.2
        ):
            return None
    header = [
        row
        for row in rows[: headings[0]]
        if row.text.strip()
        and not BRAND.search(row.text)
        and not FOOTER.match(row.text.strip())
        and not MUSICAL_METADATA.match(row.text.strip())
        and not re.search(r"based on|as published|\b(?:Key|Tempo|Time)\s*[-:]", row.text, re.I)
        and not chord_only(row.text)
    ]
    if not header or len(header) > 5:
        return None
    title = header[0].text.strip()
    overrides: dict[str, BlockOverride] = {}
    footer_pages: set[int | None] = set()
    footer_y = {
        page: min(
            row.bbox[1]
            for row in rows
            if row.page == page and row.bbox and FOOTER.match(row.text.strip())
        )
        for page in {row.page for row in rows}
        if any(row.page == page and row.bbox and FOOTER.match(row.text.strip()) for row in rows)
    }
    for row in rows:
        plain = row.text.strip()
        category: Category | None = None
        if FOOTER.match(plain):
            footer_pages.add(row.page)
        in_footer = (
            row.bbox[1] >= footer_y[row.page]
            if row.bbox and row.page in footer_y
            else row.page in footer_pages
        )
        if in_footer and plain:
            # A heading after a footer on the same page suggests an unsupported layout.
            if heading(strip_inline(plain)):
                return None
            category = "copyright"
        elif BRAND.search(plain) or re.fullmatch(r"(?:Page\s*)?\d+\s*(?:of|/)\s*\d+", plain, re.I):
            category = "furniture"
        elif plain == title:
            category = "title" if row.id == header[0].id else "furniture"
        elif row in header[1:]:
            category = "authors"
        elif document.layout and plain in {"C", "B", "A", "Am"}:
            category = "chords"
        elif document.layout and not heading(plain):
            size = max((span.size or 0 for span in row.spans), default=10)
            weight = sum(len(s.text.strip()) for s in row.spans) or 1
            marked = (
                sum(
                    len(s.text.strip())
                    for s in row.spans
                    if re.search("bold|italic|oblique", s.font or "", re.I)
                )
                / weight
            )
            if re.search(r"based on|as published|\b(?:Key|Tempo|Time)\s*[-:]", plain, re.I):
                category = "metadata"
            elif (
                chord_only(re.sub(r"[().·]", " ", plain))
                or chord_only(plain)
                or re.fullmatch(r"[\d#b/|:.()\s-]+", plain)
            ):
                category = "chords"
            elif (
                marked > 0.7
                or size < 9
                or re.search(r"\(To\s+(?:Tag|Chorus)|^\(\d+\.\)", plain, re.I)
            ):
                category = "direction"
            elif re.search(r"\(Last\s+x\)", plain, re.I):
                category = "direction"
        if category:
            for row_id, _, _ in fragments(row):
                overrides[row_id] = BlockOverride(category=category, accepted=False)
    song = process_document(document, original_text=original_text, title=title, overrides=overrides)
    if not any(section.lines for section in song.sections):
        return None
    assert song.processing is not None
    song.ccli_number = next(iter(numbers))
    song.processing.engine = "songselect"
    version = 1
    if document.layout:
        version = 3 if document.layout.songselect_recovery else 2
    song.processing.version = f"songselect-{chart_format}-{version}"
    song.processing.warnings.append(
        "Parsed SongSelect chart. Review section boundaries and credits; real export variants are still being validated."
    )
    for decision in song.processing.lines:
        decision.accepted = False
        decision.reasons = [
            reason.replace("User classification", "SongSelect format rule")
            for reason in decision.reasons
        ]
    review_navigation(song)
    return song
