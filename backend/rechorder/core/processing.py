"""Deterministic document analysis; every exclusion and uncertain repair is reviewable."""

import re
import unicodedata
from typing import Literal

from rechorder.core.documents import (
    BlockOverride,
    Category,
    ProcessingOptions,
    ProcessingReport,
    ReviewLine,
    SourceDocument,
    SourceLine,
)
from rechorder.core.models import Chord, LyricLine, MusicalBlock, Section, Song, digest
from rechorder.core.songselect_review import (
    ELIDED_SYLLABLE,
    flag_songselect_review,
    parallel_heading_edges,
    recover_songselect_rows,
    same_lyric_baseline,
)
from rechorder.core.text_rules import (
    CHORD,
    FOOTER,
    INLINE,
    chord_only,
    grouped_chord_grid,
    heading,
    normalize,
    strip_inline,
)

MUSICAL_ROLES = {
    "intro",
    "outro",
    "turnaround",
    "instrumental",
    "solo",
    "interlude",
    "vamp",
    "breakdown",
}
MUSICAL_METADATA = re.compile(r"^(?:key|tempo|bpm|time(?: signature)?)\s*[:=–—-]", re.I)
PDF_CREDIT = re.compile(
    r"^My\.Hymnary\s+#\d+|^(?:text|words|lyrics|tune|music)"
    r"(?:\s*\([^\n]*\))?\s*:|\bCCLI\s*(?:Song|Licen[sc]e)?\s*#\s*\d+",
    re.I,
)
PDF_PAGE_LABEL = re.compile(r"Page\s+(\d+)(?:\s+of\s+\d+)?", re.I)
SYLLABLE = re.compile(r"(?<=[^\W\d_])\s+-\s*(?=[^\W\d_])|(?<=[^\W\d_])\s*-\s+(?=[^\W\d_])")
SPACED_HYPHEN = re.compile(r"(?<=[^\W\d_]) +[-‐] +(?=[^\W\d_])")


def mojibake_suggestion(text: str) -> str | None:
    if not any(marker in text for marker in ("Ã", "Â", "â€", "ðŸ")):
        return None
    for encoding in ("cp1252", "latin-1"):
        try:
            fixed = text.encode(encoding).decode("utf-8")
            if fixed != text and not any(marker in fixed for marker in ("Ã", "Â", "â€", "�")):
                return fixed
        except UnicodeError:
            continue
    return None


def clean_lyric(
    raw: str,
    options: ProcessingOptions,
    start: int = 0,
    *,
    glyphs: dict[int, str] | None = None,
    songselect_recovery: bool = False,
    edited: bool = False,
) -> tuple[str, list[int], list[Chord], list[str]]:
    skipped: set[int] = set()
    inline_positions = []
    for match in INLINE.finditer(raw):
        if CHORD.fullmatch(match[1]):
            skipped.update(range(match.start(), match.end()))
            inline_positions.append((match.start(), match[1]))
    characters: list[tuple[str, int]] = []
    recovered = False
    for cluster in re.finditer(r"[^\u0300-\u036f][\u0300-\u036f]*|[\u0300-\u036f]+", raw):
        column, character = cluster.start(), cluster[0]
        if column in skipped:
            continue
        if glyphs and character == "\0" and (ligature := glyphs.get(column + start)):
            character = ligature
            recovered = True
        for c in unicodedata.normalize("NFKC", character):
            if c in "\ufeff\u200b\u00ad" or (unicodedata.category(c) == "Cc" and not c.isspace()):
                continue
            characters.append((" " if c.isspace() else c, column + start))
    joined = "".join(c for c, _ in characters)
    spaced = (
        {i for m in SPACED_HYPHEN.finditer(joined) for i in range(m.start(), m.end())}
        if not edited
        else set()
    )
    removed = spaced.copy()
    elisions = set()
    if options.repair_syllables or songselect_recovery:
        if songselect_recovery:
            elisions = {
                i for m in ELIDED_SYLLABLE.finditer(joined) for i in range(m.start(), m.end())
            }
        removed.update(elisions)
        if options.repair_syllables:
            removed.update(i for m in SYLLABLE.finditer(joined) for i in range(m.start(), m.end()))
    if removed:
        characters = [pair for i, pair in enumerate(characters) if i not in removed]
    if options.collapse_spaces:
        compact: list[tuple[str, int]] = []
        for pair in characters:
            if pair[0] == " " and (not compact or compact[-1][0] == " "):
                continue
            compact.append(pair)
        if compact and compact[-1][0] == " ":
            compact.pop()
        characters = compact
    text = "".join(c for c, _ in characters)
    columns = [column for _, column in characters]
    chords = [
        Chord(symbol=symbol, column=sum(c < position + start for c in columns))
        for position, symbol in inline_positions
    ]
    changes = []
    if recovered:
        changes.append("Recovered a verified ligature from the embedded PDF font")
    if elisions:
        changes.append("Joined an engraved syllable break in an elided word")
    if spaced:
        changes.append("Joined letters separated by a spaced hyphen")
    if inline_positions:
        changes.append("Separated inline chords")
    if text != strip_inline(raw):
        changes.append("Normalized Unicode, spacing or control characters")
    if options.repair_syllables and SYLLABLE.search(strip_inline(raw)):
        changes.append("Joined syllable spacing; confirm wording")
    return text, columns, chords, changes


def source_x(line: SourceLine, column: int) -> float:
    for span in line.spans:
        if span.bbox and span.start_column <= column < span.start_column + len(span.text):
            return span.bbox[0] + (span.bbox[2] - span.bbox[0]) * (
                column - span.start_column
            ) / max(1, len(span.text))
    if line.bbox:
        return line.bbox[0] + (line.bbox[2] - line.bbox[0]) * column / max(1, len(line.text))
    return float(column)


def fragments(line: SourceLine) -> list[tuple[str, int, str]]:
    match = re.search(r"(?:VERSE|CHORUS|BRIDGE|TURNAROUND)\s*\d+[A-Z]?\s*$", line.text)
    if match and match.start() > 0 and MUSICAL_METADATA.match(line.text.strip()):
        return [
            (line.id + ".0", 0, line.text[: match.start()]),
            (line.id + ".1", match.start(), line.text[match.start() :]),
        ]
    return [(line.id, 0, line.text)]


def pdf_chord_headings(document: SourceDocument) -> set[str]:
    """Resolve chord/heading collisions using evidence in the same PDF column."""
    if document.source_type != "pdf":
        return set()
    regions: dict[tuple[int | None, str | None], list[SourceLine]] = {}
    for row in document.lines:
        if row.bbox and row.text.strip():
            regions.setdefault((row.page, row.region), []).append(row)

    def style(row: SourceLine) -> tuple[str | None, float] | None:
        if not row.spans:
            return None
        span = row.spans[0]
        return span.font, round(span.size or 0, 1)

    chords = set()
    for rows in regions.values():
        labels = [row for row in rows if heading(row.text) and not chord_only(row.text)]
        margins = [source_x(row, 0) for row in labels]
        label_styles = {style(row) for row in labels}
        chord_styles = {
            style(row) for row in rows if chord_only(row.text) and not heading(row.text)
        }

        distinct_chord_styles = chord_styles - label_styles - {None}
        for index, row in enumerate(rows):
            if not (heading(row.text) and chord_only(row.text)):
                continue
            # A font height gives the margin tolerance in the page's own scale.
            tolerance = max((s.size or 10 for s in row.spans), default=10)
            x = source_x(row, 0)
            if (
                margins
                and x > min(margins) + tolerance
                and all(abs(x - margin) > tolerance for margin in margins)
            ):
                chords.add(row.id)
            elif labels and style(row) in distinct_chord_styles:
                chords.add(row.id)
            elif not margins and any(
                chord_only(other.text) and not heading(other.text)
                for other in rows[max(0, index - 2) : index + 3]
            ):
                chords.add(row.id)
    return chords


def direct_sheet(document: SourceDocument) -> tuple[bool, dict[str, Category]]:
    """Recognize explicit lyric sections; allow chord-bearing documents to use music rules."""
    if document.source_type not in {"txt", "text", "docx"}:
        return False, {}
    header = []
    for position, row in enumerate(document.lines):
        text = row.text.strip()
        if heading(text) and len(text.strip("[]()")) > 1 and not chord_only(text):
            index = position
            break
        if text:
            header.append(row)
    else:
        return False, {}
    roles: dict[str, Category] = {}
    if len(header) in {1, 2} and index and not document.lines[index - 1].text.strip():
        roles[header[0].id] = "title"
        if len(header) == 2:
            roles[header[1].id] = "authors"
    elif header:
        return False, {}
    for row in document.lines[index:]:
        text = row.text.strip()
        if (heading(text) and not chord_only(text)) or not text:
            continue
        if chord_only(text) or strip_inline(text) != text:
            return False, roles
    return True, roles


def analyze(
    document: SourceDocument,
    options: ProcessingOptions,
    overrides: dict[str, BlockOverride],
    glyphs_by_source: dict[str, dict[int, str]],
    *,
    songselect_title: str | None = None,
) -> ProcessingReport:
    report = ProcessingReport(
        document=document, options=options, overrides=overrides, warnings=list(document.warnings)
    )
    chord_headings = pdf_chord_headings(document)
    direct, header_roles = direct_sheet(document)
    if direct:
        report.version = "direct-lyrics-1"
    nonblank = [line for line in document.lines if line.text.strip() and not line.repeated_edge]
    title_id = None
    # Exports sometimes start with a filename before the real title/credits header.
    for first, following in zip(nonblank[:6], nonblank[1:7], strict=False):
        if heading(strip_inline(first.text)):
            break
        if (
            "|" in following.text
            and not FOOTER.match(following.text.strip())
            and not MUSICAL_METADATA.match(following.text.strip())
            and not chord_only(following.text)
            and not heading(first.text)
        ):
            title_id = first.id
            break
    if len(nonblank) >= 2:
        first, following = nonblank[:2]
        separated = any(
            not line.text.strip()
            for line in document.lines[
                document.lines.index(first) + 1 : document.lines.index(following)
            ]
        )
        structured = any(heading(strip_inline(line.text)) for line in nonblank[1:])
        if (
            not heading(first.text)
            and not chord_only(first.text)
            and not FOOTER.match(first.text)
            and (
                (structured and separated)
                or (
                    "|" in following.text
                    and not chord_only(following.text)
                    and not FOOTER.match(following.text.strip())
                )
                or heading(following.text)
                or MUSICAL_METADATA.match(following.text)
            )
        ):
            title_id = title_id or first.id
    title_text = next((line.text.strip() for line in nonblank if line.id == title_id), "")
    title_index = next((i for i, line in enumerate(document.lines) if line.id == title_id), -1)
    positions = {line.id: i for i, line in enumerate(document.lines)}
    body_started = False
    for source in document.lines:
        for row_id, start, raw in fragments(source):
            override = overrides.get(row_id)
            working = override.text if override and override.text is not None else raw
            plain = normalize(strip_inline(working)).strip()
            category: Category = "lyrics"
            confidence = 0.85
            reasons: list[str] = []
            if source.id in header_roles:
                category = header_roles[source.id]
                confidence = 0.75
                reasons.append("Inferred from the pre-section header; confirm title and credits")
            elif not plain and not chord_only(working):
                category, confidence = "blank", 1
            elif document.source_type == "pdf" and (
                PDF_CREDIT.search(plain)
                or (
                    re.match(r"^(?:words|music|lyrics) by\b", plain, re.I)
                    and ("©" in plain or re.search(r"\bmusic by\b", plain[8:], re.I))
                )
            ):
                category, confidence = "copyright", 0.98
                reasons.append("PDF attribution or licensing credit")
            elif source.repeated_edge:
                category, confidence = "furniture", 0.95
                reasons.append("Repeated page-edge text")
            elif (
                document.source_type == "pdf"
                and (page_label := PDF_PAGE_LABEL.fullmatch(plain))
                and page_label[1] == str(source.page)
                and source.bbox
                and source.page_height
                and (
                    source.bbox[1] < source.page_height * 0.15
                    or source.bbox[3] > source.page_height * 0.9
                )
            ):
                category, confidence = "furniture", 0.98
                reasons.append("Standalone page label at the page edge")
            elif FOOTER.match(plain):
                category, confidence = "copyright", 0.99
            elif MUSICAL_METADATA.match(plain):
                category, confidence = "metadata", 0.98
            elif source.id in chord_headings and heading(plain) and chord_only(working):
                category, confidence = "chords", 0.75
                reasons.append("Chord-shaped label inside a PDF music block; confirm")
            elif heading(plain):
                category, confidence = "heading", 0.99
                if plain.upper() in {"C", "B", "V"}:
                    confidence = 0.55
                    reasons.append("Single-letter heading is ambiguous; confirm")
            elif chord_only(working) or (
                document.source_type == "pdf" and grouped_chord_grid(working)
            ):
                category, confidence = "chords", 0.95
                if plain in {"A", "Am", "C"}:
                    confidence = 0.55
                    reasons.append("Single token could be a lyric or chord")
            elif (
                direct
                and body_started
                and not re.fullmatch(
                    r"(?:repeat\s+)?(?:chorus|bridge|refrain)(?:\s*[x×]\s*\d+)?", plain, re.I
                )
            ):
                category = "lyrics"
            elif source.id == title_id:
                category, confidence = "title", 0.9
            elif title_index > 0 and positions[source.id] < title_index:
                category, confidence = "furniture", 0.7
                reasons.append("Preamble before detected title; confirm exclusion")
            elif (not body_started and "|" in plain) or re.match(
                r"^(?:authors?|written by|songwriters?)\s*:", plain, re.I
            ):
                category, confidence = "authors", 0.9
            elif title_text and re.fullmatch(
                re.escape(title_text) + r"\s*[-–—]\s*\d+", plain, re.I
            ):
                category, confidence = "furniture", 0.95
                reasons.append("Song title with page number")
            elif re.fullmatch(
                r"(?:repeat\s+)?(?:chorus|refrain|bridge)(?:\s*[x×]\s*\d+)?", plain, re.I
            ) and (plain.lower().startswith("repeat") or re.search(r"[x×]\s*\d+", plain)):
                category, confidence = "direction", 0.99
            elif re.match(
                r"^(?:\(?)(?:play|repeat|hold|tacet|rit\.?|key change|modulate|[x×]\d+)\b",
                plain,
                re.I,
            ):
                category, confidence = "direction", 0.65
                reasons.append("Possible performance direction; confirm")
            if override and override.category:
                category, confidence = override.category, 1
                reasons.append("User classification")
            row = ReviewLine(
                id=row_id,
                source_id=source.id,
                source_start=start,
                original=raw,
                text=working,
                category=category,
                confidence=confidence,
                reasons=reasons,
                accepted=bool(override and override.accepted),
                # Explicit damage flags still apply to high-confidence rows.
                needs_review=confidence <= 0.70,
            )
            report.lines.append(row)
            row.suggestion = mojibake_suggestion(working)
            if row.suggestion:
                row.needs_review = True
                row.reasons.append("Possible legacy decoding of UTF-8 text")
            if "�" in working:
                row.needs_review = True
                row.reasons.append("Replacement character: original character may be lost")
            if category in {"lyrics", "chords", "heading", "direction"}:
                body_started = True
    songselect_recovery = bool(document.layout and document.layout.songselect_recovery)
    if songselect_recovery:
        known_title = songselect_title or next(
            (r.text for r in report.lines if r.category == "title"), ""
        )
        recover_songselect_rows(report, known_title)
    for row in report.lines:
        if row.category != "lyrics":
            continue
        override = overrides.get(row.id)
        edited_text = override is not None and override.text is not None
        working = row.text
        glyphs = None if edited_text else glyphs_by_source.get(row.source_id)
        row.text, row.source_columns, _chords, row.changes = clean_lyric(
            working,
            options,
            row.source_start,
            glyphs=glyphs,
            songselect_recovery=songselect_recovery and not edited_text,
            edited=edited_text,
        )
        needs_syllable_review = (
            SYLLABLE.search(row.text) or options.repair_syllables and SYLLABLE.search(working)
        )
        if needs_syllable_review and not edited_text:
            row.needs_review = True
            row.reasons.append("Spaced hyphen may be a syllable or intentional punctuation")
            if not row.suggestion and not options.repair_syllables:
                repaired, _mapping, annotations, _changes = clean_lyric(
                    working,
                    options.model_copy(update={"repair_syllables": True}),
                    row.source_start,
                    glyphs=glyphs,
                    songselect_recovery=songselect_recovery and not edited_text,
                )
                for chord in sorted(annotations, key=lambda c: c.column, reverse=True):
                    repaired = (
                        repaired[: chord.column] + f"[{chord.symbol}]" + repaired[chord.column :]
                    )
                row.suggestion = repaired
        if edited_text:
            row.source_columns = []
            row.changes.append("User wording: exact character mapping unavailable")
    unknown = set(overrides) - {row.id for row in report.lines}
    if unknown:
        raise ValueError(f"Unknown review line identifiers: {sorted(unknown)}")
    return report


def process_document(
    document: SourceDocument,
    *,
    original_text: str,
    title: str | None = None,
    options: ProcessingOptions | None = None,
    overrides: dict[str, BlockOverride] | None = None,
) -> Song:
    options = options or ProcessingOptions()
    overrides = overrides or {}
    songselect_recovery = bool(document.layout and document.layout.songselect_recovery)
    glyphs_by_source = (
        {
            row.id: {
                span.start_column + offset: glyph
                for span in row.spans
                for offset, glyph in span.recovered_glyphs.items()
            }
            for row in document.lines
        }
        if songselect_recovery
        else {}
    )
    report = analyze(document, options, overrides, glyphs_by_source, songselect_title=title)
    song = Song(title=title or "Untitled song", original_text=original_text, processing=report)
    sections: list[Section] = []
    order: list[str] = []
    current: Section | None = None
    pending: list[ReviewLine] = []
    stanza = 0
    copyright_lines: list[str] = []
    by_id = {line.id: line for line in document.lines}
    column_edges = parallel_heading_edges(report) if songselect_recovery else {}
    edited_sources = {
        row.source_id
        for row in report.lines
        if (choice := overrides.get(row.id))
        and (choice.text is not None or choice.category is not None)
    }

    multiline_paragraphs: set[int | None] = set()
    if document.source_type == "docx":
        for left, right in zip(document.lines, document.lines[1:], strict=False):
            if left.paragraph is not None and left.paragraph == right.paragraph:
                multiline_paragraphs.add(left.paragraph)

    def ensure() -> Section:
        nonlocal current
        if current is None:
            current = Section(id="verse1", label="Verse 1")
        return current

    def musical(
        row: ReviewLine, kind: Literal["chord_grid", "direction", "annotation"] = "chord_grid"
    ) -> None:
        section = ensure()
        if (
            section.musical_blocks
            and section.musical_blocks[-1].kind == kind
            and section.musical_blocks[-1].before_line == len(section.lines)
        ):
            section.musical_blocks[-1].text += "\n" + row.text.strip()
            section.musical_blocks[-1].source_ids.append(row.source_id)
            return
        section.musical_blocks.append(
            MusicalBlock(
                id=row.id,
                kind=kind,
                text=row.text.strip(),
                before_line=len(section.lines),
                source_ids=[row.source_id],
            )
        )

    def flush_chords() -> None:
        for row in pending:
            musical(row)
        pending.clear()

    def signature(section: Section) -> str:
        return digest(
            {
                "kind": section.kind,
                "label": section.label if report.version == "direct-lyrics-1" else None,
                "lines": [{"text": line.text, "stanza": line.stanza} for line in section.lines],
                "music": [
                    {"text": block.text, "kind": block.kind, "before_line": block.before_line}
                    for block in section.musical_blocks
                ],
            }
        )

    def finish() -> None:
        nonlocal current
        flush_chords()
        if current is None:
            return
        if not current.lines and not current.musical_blocks:
            existing = next((s for s in sections if s.id == current.id), None)
            if existing:
                order.append(existing.id)
                current = None
                return
            if current.kind not in MUSICAL_ROLES and report.version != "direct-lyrics-1":
                current = None
                return
        current.content_type = (
            "mixed"
            if current.lines and current.musical_blocks
            else "lyrical"
            if current.lines
            else "instrumental"
        )
        # Repeated blank lines express one stanza boundary, and leading blanks are insignificant.
        previous_stanza = None
        canonical_stanza = -1
        for line in current.lines:
            original_stanza = line.stanza
            if original_stanza != previous_stanza:
                canonical_stanza += 1
            line.stanza = canonical_stanza
            previous_stanza = original_stanza
        same = next((s for s in sections if signature(s) == signature(current)), None)
        if same:
            order.append(same.id)
        else:
            base, count = current.id, 2
            while any(s.id == current.id for s in sections):
                current.id = f"{base}_{count}"
                count += 1
            sections.append(current)
            order.append(current.id)
        current = None

    for row in report.lines:
        source = by_id[row.source_id]
        category = row.category
        plain = normalize(strip_inline(row.text)).strip()
        override = overrides.get(row.id)
        working = override.text if override and override.text is not None else row.original
        if category == "blank":
            flush_chords()
            if source.page is None or source.paragraph is not None:
                stanza += 1
            continue
        if category in {"furniture", "copyright", "metadata", "title", "authors", "unknown"}:
            flush_chords()
            if category == "title" and title is None:
                song.title = plain
            elif category == "authors":
                song.authors.extend(
                    a.strip()
                    for a in re.split(
                        r"\||;",
                        re.sub(
                            r"^(?:authors?|written by|songwriters?)\s*:\s*", "", plain, flags=re.I
                        ),
                    )
                    if a.strip()
                )
            elif category == "copyright":
                if plain not in copyright_lines:
                    copyright_lines.append(plain)
                ccli = re.search(r"CCLI\s*(?:Song\s*)?(?:No\.?\s*)?#?\s*(\d{1,10})\b", plain, re.I)
                license_match = re.search(r"CCLI\s*Licen[cs]e\s*#?\s*(\d+)", plain, re.I)
                if ccli:
                    song.ccli_number = ccli[1]
                if license_match:
                    song.licensing["ccli_license_number"] = license_match[1]
            elif category == "metadata":
                key = re.search(
                    r"\bKey\s*[:=–—-]\s*([A-G](?:#|b)?(?:m|minor|major)?)\b", plain, re.I
                )
                bpm = re.search(r"\b(?:Tempo|BPM)\s*[:=–—-]\s*(\d+(?:\.\d+)?)", plain, re.I)
                meter = re.search(r"\bTime(?: signature)?\s*[:=–—-]\s*(\d+/\d+)", plain, re.I)
                if key and song.key is None:
                    song.key = key[1]
                if bpm and 0 < float(bpm[1]) <= 400:
                    song.bpm = float(bpm[1])
                if meter:
                    song.time_signature = meter[1]
            elif category == "unknown":
                row.needs_review = True
            continue
        if category == "heading":
            finish()
            detected = heading(plain)
            current = (
                Section(id=detected[0], kind=detected[1], label=plain)
                if detected
                else Section(
                    id=("section" + re.sub(r"[^a-z0-9]+", "", plain.lower()))[:80],
                    kind="custom",
                    label=plain,
                )
            )
            stanza = 0
            inline = [m[1] for m in INLINE.finditer(working) if CHORD.fullmatch(m[1])]
            if inline:
                musical(row.model_copy(update={"id": row.id + ".chords", "text": " ".join(inline)}))
            continue
        if category == "chords":
            section = ensure()
            if section.kind in MUSICAL_ROLES:
                musical(row)
            else:
                pending.append(row)
            continue
        if category == "direction":
            flush_chords()
            repeat = re.fullmatch(
                r"(?:repeat\s+)?(chorus|refrain|bridge)(?:\s*[x×]\s*(\d+))?", plain, re.I
            )
            if repeat:
                finish()
                kind = "chorus" if repeat[1].lower() == "refrain" else repeat[1].lower()
                prior = next((s for s in reversed(sections) if s.kind == kind), None)
                if prior:
                    order.extend([prior.id] * min(int(repeat[2] or 1), 20))
                    continue
                row.needs_review = True
                row.reasons.append("Repeat target not found; retained as direction")
            musical(row, "direction")
            continue
        edited_text = override is not None and override.text is not None
        glyphs = None if edited_text else glyphs_by_source.get(row.source_id)
        text, columns, chords, _changes = clean_lyric(
            working,
            options,
            row.source_start,
            glyphs=glyphs,
            songselect_recovery=songselect_recovery and not edited_text,
            edited=edited_text,
        )
        section = ensure()
        if section.kind in MUSICAL_ROLES and section.musical_blocks and not section.lines:
            row.needs_review = True
            row.reasons.append("Lyrics follow a musical passage; confirm the section boundary")
        adjacent = len(pending) == 1 and by_id[pending[0].source_id].page == source.page
        if adjacent:
            adjacent = by_id[pending[0].source_id].region == source.region
        if adjacent and re.search(r"[|:%]|\bN\.?C\.?\b|\bx\d+\b", pending[0].text, re.I):
            adjacent = False
        if adjacent and source.page is not None:
            chord_source = by_id[pending[0].source_id]
            adjacent = bool(
                chord_source.bbox
                and source.bbox
                and 0 < source.bbox[1] - chord_source.bbox[1] <= 35
            )
        if adjacent:
            chord_row = pending.pop()
            chord_source = by_id[chord_row.source_id]
            for match in re.finditer(r"\[([^\]]+)\]|(\S+)", chord_row.text):
                symbol = match[1] or match[2]
                if CHORD.fullmatch(symbol):
                    anchor = source_x(chord_source, match.start())
                    column = (
                        sum(source_x(source, c) < anchor for c in columns)
                        if source.page is not None
                        else sum(c < match.start() for c in columns)
                    )
                    chords.append(Chord(symbol=symbol, column=column))
            chord_row.reasons.append("Attached to adjacent lyric line")
        flush_chords()
        if not text:
            continue
        if not adjacent and section.lines and source.bbox and source.page is not None:
            prior_line = (
                by_id.get(section.lines[-1].source_ids[-1])
                if section.lines[-1].source_ids
                else None
            )
            if prior_line and prior_line.page == source.page and prior_line.bbox:
                height = max(8, prior_line.bbox[3] - prior_line.bbox[1])
                if source.bbox[1] - prior_line.bbox[3] > height * 1.5:
                    if options.infer_pdf_stanzas:
                        stanza += 1
                        row.needs_review = True
                        row.changes.append("Large PDF gap used as a stanza boundary")
                    else:
                        row.reasons.append("Large PDF gap. Lyrics kept in the same stanza")
        if section.lines and multiline_paragraphs and section.lines[-1].source_ids:
            previous_source = by_id[section.lines[-1].source_ids[-1]]
            if (
                previous_source.paragraph in multiline_paragraphs
                and previous_source.paragraph != source.paragraph
            ):
                stanza += 1
        lyric = LyricLine(
            text=text,
            chords=chords,
            stanza=stanza,
            source_ids=[source.id],
            source_columns=row.source_columns,
        )
        if songselect_recovery and section.lines:
            previous = section.lines[-1]
            prior_fragment = by_id[previous.source_ids[-1]]
            if (
                previous.stanza == stanza
                and source.id not in edited_sources
                and prior_fragment.id not in edited_sources
                and not (
                    section.musical_blocks
                    and section.musical_blocks[-1].before_line == len(section.lines)
                )
                and same_lyric_baseline(prior_fragment, source)
                and not (
                    source.page is not None
                    and prior_fragment.bbox
                    and source.bbox
                    and any(
                        prior_fragment.bbox[2] < edge <= source.bbox[0] + 6
                        for edge in column_edges.get(source.page, ())
                    )
                )
            ):
                offset = len(previous.text) + 1
                previous.text += " " + lyric.text
                previous.chords.extend(
                    chord.model_copy(update={"column": chord.column + offset})
                    for chord in lyric.chords
                )
                previous.source_ids.extend(lyric.source_ids)
                previous.source_columns = []
                row.changes.append("Joined same-baseline lyric fragments")
                continue
        if options.join_pdf_wraps and section.lines and source.bbox:
            previous = section.lines[-1]
            prior_source = by_id.get(previous.source_ids[-1]) if previous.source_ids else None
            if (
                prior_source
                and prior_source.page == source.page
                and prior_source.block == source.block
                and prior_source.bbox
                and source.page_width
                and prior_source.bbox[2] >= source.page_width * 0.8
                and previous.stanza == stanza
                and not chords
                and not previous.chords
            ):
                previous.text += " " + lyric.text
                previous.source_ids.extend(lyric.source_ids)
                previous.source_columns = []
                row.needs_review = True
                row.changes.append("Joined possible PDF wrap; confirm boundary")
                continue
        section.lines.append(lyric)
    finish()
    song.sections, song.arrangement = sections, order
    song.authors = list(dict.fromkeys(song.authors))
    song.copyright = "\n".join(copyright_lines)
    if document.layout and document.layout.route == "songselect":
        flag_songselect_review(report)
    return Song.model_validate(song.model_dump())
