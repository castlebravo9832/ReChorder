"""Fit reviewed lyric text to two-line slides in reading order."""

from math import inf

from rechorder.core.models import Theme
from rechorder.core.slide_fonts import advance, text_width, width_limit

WEAK_ENDINGS = frozenset("a an the my your our their to of in for with and or".split())


def wrap_line(text: str, limit: float, family: str) -> list[str]:
    space = advance(family, " ")
    words = text.split()
    widths = [text_width(word, family) for word in words]
    oversized = next(
        (word for word, width in zip(words, widths, strict=True) if width > limit), None
    )
    if oversized:
        raise ValueError(
            f"A single word exceeds the slide width: {oversized[:40]!r}. Reduce the font size or review the lyric in the song editor."
        )
    if sum(widths) + space * (len(words) - 1) <= limit:
        return [" ".join(words)] if words else []

    # At each word, consider every following break that fits, including the final line.
    # Penalize unused space quadratically so a long phrase gets balanced lines.
    n = len(words)
    costs = [inf] * n + [0.0]
    ends = [n] * n
    for start in reversed(range(n)):
        width = -space
        for index in range(start, n):
            width += space + widths[index]
            if width > limit:
                break
            end = index + 1
            cost = costs[end] + 10 + 8 * (1 - width / limit) ** 2
            if end < n:
                if words[index].endswith((",", ";", ":", ".", "!", "?", "—")):
                    cost -= 1.5
                elif words[index].casefold() in WEAK_ENDINGS:
                    cost += 1
            if end == start + 1:
                cost += 3
            if cost < costs[start]:
                costs[start], ends[start] = cost, end
    lines = []
    start = 0
    while start < n:
        end = ends[start]
        lines.append(" ".join(words[start:end]))
        start = end
    return lines


def balanced_pairs(lines: list[str], theme: Theme, avoid_orphans: bool) -> list[list[str]]:
    limit = width_limit(theme)
    space = advance(theme.font, " ")
    rows = []
    sources = []
    for source, text in enumerate(lines):
        pieces = wrap_line(text, limit, theme.font)
        rows.extend(pieces)
        sources.extend([source] * len(pieces))
    widths = [text_width(row, theme.font) for row in rows]
    n = len(rows)
    costs = [inf] * n + [0.0]
    choices: list[tuple[int, list[str]]] = [(n, [])] * n
    for i in reversed(range(n)):
        # One row can stand alone. Two ordinary rows share a slide. Three short
        # rows may share two display lines if that avoids a poorly populated slide.
        candidates = [(i + 1, [rows[i]], 3.0 if avoid_orphans else 0.0)]
        if i + 1 < n:
            candidates.append((i + 2, rows[i : i + 2], abs(widths[i] - widths[i + 1]) / limit))
        if avoid_orphans and i + 2 < n:
            for join in (i, i + 1):
                joined_width = widths[join] + space + widths[join + 1]
                if joined_width > limit or sources[join] == sources[join + 1]:
                    continue
                pair = rows[i : i + 3]
                pair[join - i : join - i + 2] = [" ".join(rows[join : join + 2])]
                other_width = widths[i + 2 if join == i else i]
                penalty = 8 + abs(joined_width - other_width) / limit
                if rows[join].endswith((".", "?", "!")):
                    penalty += 3
                candidates.append((i + 3, pair, penalty))
        for end, slide, penalty in candidates:
            cost = 10 + penalty + costs[end]
            if end < n and sources[end - 1] == sources[end]:
                cost += 2  # Prefer to keep both halves of a wrapped lyric together.
            if cost < costs[i]:
                costs[i], choices[i] = cost, (end, slide)
    slides = []
    i = 0
    while i < n:
        i, slide = choices[i]
        slides.append(slide)
    return slides
