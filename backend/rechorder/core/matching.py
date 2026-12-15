"""Explainable similarity for reuse suggestions."""

import re
from collections import defaultdict
from itertools import takewhile
from pathlib import Path

from rechorder.core.documents import SourceDocument
from rechorder.core.lyric_text import clean_display_text
from rechorder.core.models import Section, Song
from rechorder.core.songselect import CCLI_SONG
from rechorder.core.text_rules import FOOTER, chord_only, heading, strip_inline
from rechorder.storage.repositories import normalized


def shingles(text: str) -> set[tuple[str, ...]]:
    words = normalized(text).split()
    return {tuple(words[i : i + 3]) for i in range(len(words) - 2)}


def match_song(document: SourceDocument, source_hash: str | None, song: Song) -> dict | None:
    text = "\n".join(row.text for row in document.lines)
    numbers = set(CCLI_SONG.findall(text))
    titles = {normalized(row.text) for row in document.lines[:8] if row.text.strip()}
    stem = Path(document.filename).stem
    stem = re.sub(r"[-_ ]+(?:chords?|lyrics?|lead\s*sheet)(?:[-_ ].*)?$", "", stem, flags=re.I)
    titles.add(normalized(stem))
    source_lyrics = "\n".join(
        strip_inline(row.text)
        for row in document.lines
        if not row.repeated_edge
        and not FOOTER.match(row.text.strip())
        and not chord_only(row.text)
        and not heading(strip_inline(row.text))
    )
    saved = shingles("\n".join(line.text for section in song.sections for line in section.lines))
    incoming = shingles(source_lyrics)
    common = saved & incoming
    similarity = 2 * len(common) / (len(saved) + len(incoming)) if saved and incoming else 0
    reasons = []
    priority: float = 0
    if source_hash and source_hash == song.source_blob_hash:
        reasons.append("Same original document bytes")
        priority = 4
    if song.ccli_number and song.ccli_number in numbers:
        reasons.append("Same CCLI song number")
        priority = max(priority, 3)
    if any(normalized(title) in titles for title in [song.title, *song.alternate_titles]):
        reasons.append("Same title; wording and arrangement may differ")
        priority = max(priority, 2)
    header = takewhile(lambda row: not heading(row.text), document.lines[:8])
    attribution = {normalized(row.text) for row in header if row.text.strip()}
    attribution.discard(normalized(song.title))
    attribution.update(
        normalized(row.text)
        for row in document.lines
        if re.match(
            r"^(?:©|copyright|written by|authors?\s*:|songwriters?\s*:)", row.text.strip(), re.I
        )
    )
    if priority or similarity >= 0.65:
        if any(
            author and any(f" {author} " in f" {credit} " for credit in attribution)
            for author in map(normalized, song.authors)
        ):
            reasons.append("Matching writer credit")
            if priority == 2:
                priority = 2.5
    if similarity >= 0.65 and len(common) >= 6:
        reasons.append("Substantial overlap in lyric word sequences")
        priority = max(priority, 1)
    if not priority:
        return None
    if numbers and song.ccli_number and song.ccli_number not in numbers:
        reasons.append("Different CCLI number: this may be another version")
    return {
        "song_id": str(song.id),
        "title": song.title,
        "ccli_number": song.ccli_number,
        "authors": song.authors,
        "revision_id": str(song.revision_id),
        "revision_number": song.revision_number,
        "similarity": round(similarity * 100, 1),
        "reasons": reasons,
        "priority": priority,
    }


def arrangement_order(incoming: Song, saved: Song) -> list[str] | None:
    def signature(section: Section) -> tuple[str, str]:
        lyrics = " ".join(
            clean_display_text(line.text, expand_contractions=True)[0] for line in section.lines
        )
        return section.kind, normalized(lyrics) if lyrics else normalized(section.label)

    sections_by_signature: dict[tuple[str, str], list[str]] = defaultdict(list)
    for section in saved.sections:
        sections_by_signature[signature(section)].append(section.id)
    mapped = {}
    for section in incoming.sections:
        candidates = sections_by_signature.get(signature(section), [])
        if section.id in candidates:
            mapped[section.id] = section.id
        elif len(candidates) == 1:
            mapped[section.id] = candidates[0]
    if not incoming.arrangement or any(key not in mapped for key in incoming.arrangement):
        return None
    return [mapped[key] for key in incoming.arrangement]
