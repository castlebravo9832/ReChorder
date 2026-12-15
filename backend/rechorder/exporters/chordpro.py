"""Serialize the saved chart arrangement independently of slide generation."""

import re
from collections import defaultdict

from rechorder.core.chordpro import KINDS, TOKEN
from rechorder.core.models import LyricLine, Song
from rechorder.core.text_rules import CHORD


def directive(name: str, value: str) -> str:
    if any(c in value for c in "{}\n\r"):
        raise ValueError(f"Cannot encode braces or line breaks in ChordPro {name}")
    return "{" + name + ": " + value + "}"


def inline(line: LyricLine) -> str:
    if any(c in line.text for c in "[]\n\r") or line.text.lstrip().startswith(("{", "#")):
        raise ValueError("Review literal brackets, directives or line breaks before chart export")
    pieces = []
    pos = 0
    for chord in sorted(line.chords, key=lambda c: c.column):
        if (
            chord.column > len(line.text)
            or not chord.symbol
            or any(c in chord.symbol for c in "[]\r\n")
        ):
            raise ValueError("Review chord symbols and out-of-range anchors before chart export")
        pieces.extend([line.text[pos : chord.column], "[" + chord.symbol + "]"])
        pos = chord.column
    return "".join([*pieces, line.text[pos:]])


def export_chordpro(song: Song) -> str:
    fields = [
        ("title", song.title),
        *(("subtitle", s) for s in song.alternate_titles),
        *(("meta", "author " + s) for s in song.authors),
        *(("meta", "publisher " + s) for s in song.publishers),
        *(("copyright", s) for s in song.copyright.splitlines()),
        ("key", song.key),
        ("time", song.time_signature),
        ("tempo", f"{song.bpm:g}" if song.bpm else None),
        ("meta", "ccli " + song.ccli_number if song.ccli_number else None),
    ]
    rows = [directive(k, v) for k, v in fields if v]
    sections = {s.id: s for s in song.sections}
    for sid in song.arrangement or list(sections):
        section = sections[sid]
        kind = section.kind if section.kind in KINDS else "verse"
        rows.extend(["", directive("start_of_" + kind, section.label)])
        blocks: dict[int, list[str]] = defaultdict(list)
        for block in section.musical_blocks:
            if block.before_line > len(section.lines):
                raise ValueError("Review musical passage position before chart export")
            for text in block.text.splitlines():
                # Normalise simple chord grids to bracket notation. Other directions
                # remain printable comments, never executable source directives.
                tokens = text.split()
                if (
                    block.kind == "chord_grid"
                    and TOKEN.search(text)
                    and re.fullmatch(r"[\s|:%/.-]*", TOKEN.sub("", text))
                ):
                    blocks[block.before_line].append(text)
                elif (
                    block.kind == "chord_grid"
                    and tokens
                    and all(CHORD.fullmatch(t.strip("[]")) for t in tokens)
                ):
                    blocks[block.before_line].append(
                        " ".join("[" + t.strip("[]") + "]" for t in tokens)
                    )
                else:
                    blocks[block.before_line].append(directive("comment", text))
        for i, line in enumerate(section.lines):
            if i and line.stanza != section.lines[i - 1].stanza:
                rows.append("")
            rows.extend(blocks[i])
            rows.append(inline(line))
        rows.extend(blocks[len(section.lines)])
        rows.append("{end_of_" + kind + "}")
    return "\n".join(rows) + "\n"
