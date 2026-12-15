"""Offline, single-song ChordPro reader for the editable chart subset."""

import re
from pathlib import Path

from rechorder.core.documents import Category, ProcessingReport, ReviewLine, SourceDocument
from rechorder.core.models import Chord, LyricLine, MusicalBlock, Section, Song
from rechorder.core.text_rules import heading

EXTENSIONS = (".chordpro", ".cho", ".chopro", ".crd", ".pro")
DIRECTIVE = re.compile(r"\{([\w!-]+)(?:(?:\s*:\s*|\s+)([^{}]*))?\}")
TOKEN = re.compile(r"\[([^\[\]]+)\]")
ALIASES = {
    "t": "title",
    "st": "subtitle",
    "c": "comment",
    "ci": "comment_italic",
    "cb": "comment_box",
    "ns": "new_song",
    **{
        short + letter: long + kind
        for letter, kind in [
            ("v", "verse"),
            ("c", "chorus"),
            ("b", "bridge"),
            ("t", "tab"),
            ("g", "grid"),
        ]
        for short, long in [("so", "start_of_"), ("eo", "end_of_")]
    },
}
KINDS = {"verse", "chorus", "bridge"}


def split_inline(raw: str, source_id: str, stanza: int) -> LyricLine:
    text = []
    columns: list[int] = []
    chords = []
    pos = 0
    for match in TOKEN.finditer(raw):
        text.append(raw[pos : match.start()])
        columns.extend(range(pos, match.start()))
        chords.append(Chord(symbol=match[1], column=len(columns)))
        pos = match.end()
    text.append(raw[pos:])
    columns.extend(range(pos, len(raw)))
    return LyricLine(
        text="".join(text),
        chords=chords,
        stanza=stanza,
        source_ids=[source_id],
        source_columns=columns,
    )


def parse_chordpro(document: SourceDocument, original_text: str) -> Song:
    if Path(document.filename).suffix.lower() == ".pro" and not any(
        DIRECTIVE.fullmatch(r.text.strip()) or TOKEN.search(r.text) for r in document.lines
    ):
        raise ValueError(
            "Expected a text ChordPro chart. Native ProPresenter .pro files are unsupported."
        )
    report = ProcessingReport(
        engine="chordpro", version="chordpro-1", document=document, warnings=list(document.warnings)
    )
    song = Song(
        title=Path(document.filename).stem or "Untitled song",
        original_text=original_text,
        processing=report,
    )
    section: Section | None = None
    skipped = ""
    environment = ""
    stanza = 0
    blank = False
    seen_content = False

    def begin(kind: str = "verse", label: str = "") -> Section:
        nonlocal section, stanza, blank
        section = Section(
            id=f"section{len(song.sections) + 1}", kind=kind, label=label or kind.title()
        )
        song.sections.append(section)
        song.arrangement.append(section.id)
        stanza, blank = 0, False
        return section

    for row in document.lines:
        raw = row.text
        value = raw.strip()
        category: Category = "metadata"
        warning = ""
        projected = raw
        columns: list[int] = []
        match = DIRECTIVE.fullmatch(value)
        name, arg = (
            (ALIASES.get(match[1].lower(), match[1].lower()), (match[2] or "").strip())
            if match
            else ("", "")
        )
        if skipped:
            if name == "end_of_" + skipped:
                skipped = ""
            category = "direction"
        elif name == "new_song":
            if seen_content:
                raise ValueError(
                    "This ChordPro file contains multiple songs. Import one song per file."
                )
        elif name in {
            "title",
            "subtitle",
            "artist",
            "composer",
            "lyricist",
            "copyright",
            "key",
            "time",
            "tempo",
            "meta",
            "ccli",
        }:
            if name == "title" and arg:
                song.title = arg
                category = "title"
            elif name == "subtitle" and arg:
                song.alternate_titles.append(arg)
            elif name in {"artist", "composer", "lyricist"} and arg:
                song.authors.append(arg)
                category = "authors"
            elif name == "copyright":
                song.copyright = "\n".join(filter(None, [song.copyright, arg]))
                category = "copyright"
            elif name == "key":
                song.key = arg
            elif name == "time":
                song.time_signature = arg
            elif (
                name == "tempo"
                and re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]+)?", arg)
                and 0 < float(arg) <= 400
            ):
                song.bpm = float(arg)
            elif name in {"meta", "ccli"}:
                key, _, data = arg.partition(" ")
                if name == "ccli":
                    key, data = "ccli", arg
                if key.lower() == "ccli" and re.fullmatch(r"[0-9]{1,10}", data.strip()):
                    song.ccli_number = data.strip()
                elif key.lower() == "author" and data.strip():
                    song.authors.append(data.strip())
                    category = "authors"
                elif key.lower() == "publisher" and data.strip():
                    song.publishers.append(data.strip())
                else:
                    warning = "Metadata retained in original only"
            else:
                warning = "Empty or unsupported metadata value"
        elif name.startswith("start_of_"):
            kind = name.removeprefix("start_of_")
            category = "heading"
            if kind in KINDS:
                environment = kind
                label = re.fullmatch(r"""label=(["'])(.*?)\1""", arg)
                begin(kind, label[2] if label else arg)
            else:
                skipped = kind.partition("-")[0]
                warning = "Unsupported environment retained in original only"
        elif name.startswith("end_of_"):
            if name != "end_of_" + environment:
                warning = "Unmatched section delimiter"
            environment = ""
            section = None
            category = "heading"
        elif name == "chorus":
            chorus = next((s for s in reversed(song.sections) if s.kind == "chorus"), None)
            if chorus:
                song.arrangement.append(chorus.id)
            if not chorus or arg:
                warning = "Review chorus reference or its occurrence label"
            section = None
            category = "direction"
        elif name in {"comment", "comment_italic", "comment_box", "highlight"}:
            h = heading(arg)
            if h and not environment:
                begin(h[1], arg)
                category = "heading"
            elif arg:
                target = section or begin()
                target.musical_blocks.append(
                    MusicalBlock(
                        id=row.id,
                        kind="annotation",
                        text=arg,
                        before_line=len(target.lines),
                        source_ids=[row.id],
                    )
                )
                category = "direction"
        elif name or value.startswith("{"):
            warning = "Uninterpreted directive retained in original only"
            category = "unknown"
        elif value.startswith("#"):
            category = "furniture"
        elif not value:
            blank = True
            category = "blank"
        elif (
            not environment
            and (label_info := heading(value))
            and len(value) > 1
            and "[" not in value
        ):
            begin(label_info[1], value)
            category = "heading"
        else:
            target = section or begin()
            lyric = split_inline(raw, row.id, stanza)
            if lyric.chords and re.fullmatch(r"[\s|:%/.-]*", lyric.text):
                target.musical_blocks.append(
                    MusicalBlock(
                        id=row.id, text=raw, before_line=len(target.lines), source_ids=[row.id]
                    )
                )
                category = "chords"
            else:
                if blank and target.lines:
                    stanza += 1
                lyric.stanza = stanza
                target.lines.append(lyric)
                projected, columns = lyric.text, lyric.source_columns
                category = "lyrics"
                if any(ch in lyric.text for ch in "[]") or any(
                    c.symbol.startswith("*") for c in lyric.chords
                ):
                    warning = "Review bracket syntax or inline annotation"
            blank = False
        seen_content |= bool(value and not value.startswith("#") and name != "new_song")
        if warning:
            message = f"{warning} (line {row.paragraph or row.id})"
            report.warnings.append(message)
        report.lines.append(
            ReviewLine(
                id=row.id,
                source_id=row.id,
                original=raw,
                text=projected,
                source_columns=columns,
                category=category,
                confidence=0 if warning else 1,
                needs_review=bool(warning),
                reasons=[warning] if warning else [],
            )
        )
    if skipped or environment:
        report.warnings.append("Unclosed ChordPro environment at end of file")
    for part in song.sections:
        part.content_type = (
            "mixed"
            if part.lines and part.musical_blocks
            else "lyrical"
            if part.lines
            else "instrumental"
        )
    if not any(s.lines or s.musical_blocks for s in song.sections):
        raise ValueError("No supported lyrics or musical passages in this ChordPro chart")
    return Song.model_validate(song.model_dump())
