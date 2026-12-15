"""Optional display transformations with positions for chord annotations."""

import re
from collections.abc import Iterable, Iterator

MODERN_CONTRACTIONS = {
    "ain't": None,
    "can't": "can not",
    "won't": "will not",
    "shan't": "shall not",
    "let's": "let us",
}
MUSICAL_CONTRACTIONS = {
    "'tis": "it is",
    "'twas": "it was",
    "e'en": "even",
    "e'er": "ever",
    "ev'ry": "every",
    "heav'n": "heaven",
    "heav'nly": "heavenly",
    "ne'er": "never",
    "o'er": "over",
    "pow'r": "power",
}
CONTRACTIONS = MODERN_CONTRACTIONS | MUSICAL_CONTRACTIONS
MUSICAL_CONTRACTION = re.compile(
    r"(?<![\w'’‘])(?:"
    + "|".join(word.replace("'", "['’‘]") for word in MUSICAL_CONTRACTIONS)
    + r")(?![\w'’‘])",
    re.I,
)

CONTRACTION = re.compile(
    r"(?<!\w)(?:"
    + "|".join(word.replace("'", "['’‘]") for word in CONTRACTIONS)
    + r"|[a-z]+['’](?:m|re|ve|ll)|[a-z]+n['’]t)\b",
    re.I,
)


def contraction_text(word: str) -> str:
    original = word.replace("’", "'").replace("‘", "'")
    lower = original.lower()
    if lower in CONTRACTIONS:
        expanded = CONTRACTIONS[lower] or word
    elif lower.endswith("n't"):
        expanded = original[:-3] + " not"
    else:
        stem, ending = original.split("'")
        expanded = stem + " " + {"m": "am", "re": "are", "ve": "have", "ll": "will"}[ending.lower()]
    if word.isupper():
        return expanded.upper()
    return expanded[:1].upper() + expanded[1:] if word.lstrip("'’‘")[:1].isupper() else expanded


def parentheticals(text: str) -> Iterator[tuple[int, int, str]]:
    depth = 0
    start = 0
    for index, char in enumerate(text):
        if char == "(":
            if depth == 0:
                start = index
            depth += 1
        elif char == ")" and depth:
            depth -= 1
            if depth == 0:
                yield start, index + 1, " "


def replace_ranges(
    text: str, columns: list[int], replacements: Iterable[tuple[int, int, str]]
) -> tuple[str, list[int]]:
    parts: list[str] = []
    boundaries = sorted(enumerate(columns), key=lambda entry: entry[1])
    delta = 0
    previous = 0
    index = 0
    for start, end, value in replacements:
        parts.extend((text[previous:start], value))
        while index < len(boundaries) and boundaries[index][1] < end:
            slot, column = boundaries[index]
            columns[slot] = (
                column + delta
                if column < start
                else start + delta + min(column - start, len(value))
            )
            index += 1
        delta += len(value) - (end - start)
        previous = end
    for slot, column in boundaries[index:]:
        columns[slot] = column + delta
    parts.append(text[previous:])
    return "".join(parts), columns


def clean_display_text(
    text: str,
    *,
    remove_parentheticals: bool = False,
    expand_contractions: bool = False,
    musical_contractions_only: bool = False,
    columns: list[int] | None = None,
) -> tuple[str, list[int]]:
    mapped = [] if columns is None else [min(column, len(text)) for column in columns]
    if remove_parentheticals:
        text, mapped = replace_ranges(text, mapped, parentheticals(text))
    if expand_contractions:
        pattern = MUSICAL_CONTRACTION if musical_contractions_only else CONTRACTION
        text, mapped = replace_ranges(
            text,
            mapped,
            ((m.start(), m.end(), contraction_text(m[0])) for m in pattern.finditer(text)),
        )
    text, mapped = replace_ranges(
        text,
        mapped,
        ((m.start(), m.end(), " ") for m in re.finditer(r"[^\S\r\n]+", text)),
    )
    leading = len(text) - len(text.lstrip())
    text = text.strip()
    return text, [min(len(text), max(0, column - leading)) for column in mapped]
