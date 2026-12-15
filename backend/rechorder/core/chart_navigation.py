"""Resolve printed chart destinations for review and lyric ending selection."""

import re

from rechorder.core.models import Section, Song
from rechorder.core.text_rules import heading

CUE = re.compile(
    r"^\(?(?:(?:last\s+(?:x|time)|\d+(?:st|nd|rd|th)\s+(?:x|time|ending))\b"
    r"|(?:to|repeat)\s+(?:the\s+)?(?:v(?:erse)?|ch(?:orus)?|br(?:idge)?|tag|ending|outro"
    r"|turn(?:around)?|ta|intro|instr(?:umental)?|vamp|pre[- ]?ch(?:orus)?)(?=[.\s\d)]|$))",
    re.I,
)
SIMPLE_JUMP = re.compile(r"^\(To\s+([^()/]+)\)$", re.I)
ALIASES = {
    "v": "verse",
    "ch": "chorus",
    "br": "bridge",
    "turn": "turnaround",
    "ta": "turnaround",
    "instr": "instrumental",
    "pre-ch": "pre-chorus",
}


NUMBERED_ENDING = re.compile(r"\((?:[1-9]\d*\.|[1-9]\d*(?:st|nd|rd|th)\s+ending)\)", re.I)


def jump_targets(text: str, sections: list[Section]) -> list[Section]:
    match = SIMPLE_JUMP.fullmatch(text)
    if not match:
        return []
    label = re.sub(r"([a-z-]+)\.?\s*", r"\1 ", match[1].casefold(), count=1).strip()
    prefix, _, suffix = label.partition(" ")
    target = heading(f"{ALIASES.get(prefix, prefix)} {suffix}")
    if target is None:
        return []
    if suffix:
        return [section for section in sections if heading(section.label) == target]
    return [section for section in sections if section.kind == target[1]]


def chart_endings(section: Section, sections: list[Section]) -> dict[str, range]:
    """Map clearly marked terminal lyric spans to distinct printed destinations."""
    starts: list[int] = []
    destinations: list[list[str]] = []
    for block in section.musical_blocks:
        for row in block.text.splitlines():
            cue = row.strip()
            if NUMBERED_ENDING.fullmatch(cue):
                starts.append(block.before_line)
                destinations.append([])
            elif destinations and block.kind == "direction" and CUE.match(cue):
                targets = jump_targets(cue, sections)
                destinations[-1].append(targets[0].id if len(targets) == 1 else "")
    if len(starts) < 2 or starts != sorted(set(starts)) or starts[-1] >= len(section.lines):
        return {}
    if any(len(targets) != 1 or not targets[0] for targets in destinations):
        return {}
    by_target = {
        targets[0]: range(start, end)
        for targets, start, end in zip(
            destinations, starts, [*starts[1:], len(section.lines)], strict=True
        )
    }
    return by_target if len(by_target) == len(starts) else {}


def review_navigation(song: Song) -> None:
    report = song.processing
    if report is None:
        return
    for row in report.lines:
        text = row.text.strip()
        if row.accepted or row.category != "direction" or not CUE.match(text):
            continue
        row.needs_review = True
        if not SIMPLE_JUMP.fullmatch(text):
            row.reasons.append("Verify the arrangement for this repeat or ending cue")
            continue
        candidates = jump_targets(text, song.sections)
        row.reasons.append(
            f"Printed direction points to {candidates[0].label}. Verify when to take the jump"
            if len(candidates) == 1
            else "Verify the arrangement to resolve this direction"
        )
