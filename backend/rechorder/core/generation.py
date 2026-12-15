from collections import Counter
from itertools import zip_longest
from typing import Literal
from uuid import uuid5

from rechorder.core.chart_navigation import NUMBERED_ENDING, SIMPLE_JUMP, chart_endings
from rechorder.core.lyric_text import clean_display_text
from rechorder.core.models import (
    EndingChange,
    GenerationConfig,
    LyricLine,
    MusicalBlock,
    Presentation,
    Section,
    Slide,
    Song,
    digest,
)
from rechorder.core.parsing import transform
from rechorder.core.slide_fonts import fit_auxiliary_slide
from rechorder.core.slide_layout import balanced_pairs


def split_lines(lines: list[str], limit: int, avoid_orphans: bool) -> list[list[str]]:
    chunks = [lines[i : i + limit] for i in range(0, len(lines), limit)]
    if (
        avoid_orphans
        and limit >= 3
        and len(chunks) >= 2
        and len(chunks[-1]) == 1
        and len(chunks[-2]) > 2
    ):
        chunks[-1].insert(0, chunks[-2].pop())
    return chunks


def render_line(line: LyricLine, config: GenerationConfig) -> str:
    chords = (
        sorted(line.chords, key=lambda chord: chord.column, reverse=True)
        if config.include_chords
        else []
    )
    cleaned, columns = clean_display_text(
        line.text,
        remove_parentheticals=config.remove_parentheticals,
        expand_contractions=config.expand_contractions,
        musical_contractions_only=True,
        columns=[chord.column for chord in chords],
    )
    text = transform(cleaned, config.remove_punctuation, config.capitalization)
    offsets = [
        len(transform(cleaned[:offset], config.remove_punctuation, config.capitalization))
        for offset in columns
    ]
    if config.remove_punctuation:
        text, offsets = clean_display_text(text, columns=offsets)
    # Map source chord columns through lyric transformations without stripping chord syntax.
    for chord, column in zip(chords, offsets, strict=True):
        text = text[:column] + f"[{chord.symbol}]" + text[column:]
    return text


def generate(
    song: Song, config: GenerationConfig, arrangement: list[str] | None = None
) -> Presentation:
    order = song.arrangement if arrangement is None else arrangement
    if not order:
        raise ValueError("Choose at least one section for the arrangement")
    sections = {s.id: s for s in song.sections}
    if set(order) - sections.keys():
        raise ValueError("Arrangement references unknown sections")
    for key, indices in config.manual_breaks.items():
        if key not in sections or any(i <= 0 or i >= len(sections[key].lines) for i in indices):
            raise ValueError("Manual break must precede an existing line after the first line")
    replacements: dict[tuple[str, str], str] = {}
    for ending in config.transition_endings:
        transition = (ending.section_id, ending.next_section_id)
        if any(section_id not in sections for section_id in transition):
            raise ValueError("A transition ending references an unknown section")
        if (
            transition in replacements
            or not sections[ending.section_id].lines
            or not ending.last_line.strip()
        ):
            raise ValueError("Specify one nonblank ending for each lyrical section transition")
        replacements[transition] = ending.last_line.strip()
    slides: list[Slide] = []
    changes: list[EndingChange] = []

    def add(
        section_id: str,
        occurrence: int,
        position: int,
        lines: list[str],
        kind: Literal["lyrics", "title", "copyright", "instrumental"] = "lyrics",
        label: str = "",
        section_label: str = "",
    ) -> None:
        if len(slides) >= 10000:
            raise ValueError("Presentation exceeds 10,000 slides")
        identity = f"{song.revision_id}:{section_id}:{occurrence}:{position}:{kind}"
        slides.append(
            Slide(
                id=uuid5(song.id, identity),
                song_id=song.id,
                revision_id=song.revision_id,
                section_id=section_id,
                occurrence=occurrence,
                position=position,
                lines=lines,
                theme=config.theme
                if kind == "lyrics"
                else fit_auxiliary_slide(lines, config.theme),
                kind=kind,
                label=label,
                section_label=section_label,
            )
        )

    if config.title_slide:
        add("title", 0, 0, [song.title], "title")
    occurrences: Counter[str] = Counter()
    for visit, (section_id, following) in enumerate(zip_longest(order, order[1:])):
        assert section_id is not None
        section = sections[section_id]
        occurrences[section_id] += 1
        if section.content_type == "instrumental" and not config.include_non_lyrical:
            continue
        if (
            section.content_type == "instrumental"
            and not section.musical_blocks
            and not section.lines
        ):
            add(
                section_id,
                occurrences[section_id],
                0,
                [section.label],
                "instrumental",
                section_label=section.label,
            )
            continue
        groups: list[list[LyricLine]] = []
        group_starts: list[int] = []
        endings = chart_endings(section, song.sections)
        selected = endings.get(following or "")
        tail_start = (
            min(span.start for span in endings.values()) if selected else len(section.lines)
        )
        indices = [
            index
            for index in range(len(section.lines))
            if index < tail_start or selected and index in selected
        ]
        music = [
            block
            for block in section.musical_blocks
            if config.include_non_lyrical
            and (
                selected is None
                or (
                    (
                        block.before_line < tail_start
                        or block.before_line in selected
                        or block.before_line >= len(section.lines)
                    )
                    and not any(
                        NUMBERED_ENDING.fullmatch(row.strip()) or SIMPLE_JUMP.fullmatch(row.strip())
                        for row in block.text.splitlines()
                    )
                )
            )
        ]
        music_indices = {block.before_line for block in music}
        replacement = replacements.get((section_id, following)) if following else None
        if selected or replacement:
            changes.append(
                EndingChange(
                    visit_index=visit,
                    source="manual" if replacement else "chart",
                    lines=[],
                )
            )
        for index in indices:
            line = section.lines[index]
            if replacement is not None and index == indices[-1]:
                line = LyricLine(text=replacement, stanza=line.stanza)
            if (selected and index in selected) or (replacement and index == indices[-1]):
                if rendered := render_line(line, config).strip():
                    changes[-1].lines.append(rendered)
            stanza_break = (
                config.preserve_stanzas
                and index > 0
                and line.stanza != section.lines[index - 1].stanza
            )
            if (
                not groups
                or stanza_break
                or index in config.manual_breaks.get(section_id, [])
                or index in music_indices
            ):
                groups.append([])
                group_starts.append(index)
            groups[-1].append(line)
        position = 0

        def add_music(
            before: int,
            section: Section = section,
            section_id: str = section_id,
            blocks: list[MusicalBlock] = music,
        ) -> None:
            for block_index, block in enumerate(blocks):
                if min(block.before_line, len(section.lines)) == before:
                    lines = [section.label]
                    if block.kind != "chord_grid" or config.include_chords:
                        lines.extend(block.text.splitlines())
                    add(
                        section_id,
                        occurrences[section_id],
                        block_index,
                        lines,
                        "instrumental",
                        section_label=section.label,
                    )

        for before, group in zip(group_starts, groups, strict=True):
            add_music(before)
            visible = [
                row.strip()
                for line in group
                for row in render_line(line, config).splitlines()
                if row.strip()
            ]
            if config.lines_per_slide == 2:
                chunks = balanced_pairs(visible, config.theme, config.avoid_orphans)
            else:
                chunks = split_lines(visible, config.lines_per_slide, config.avoid_orphans)
            for lines in chunks:
                add(
                    section_id,
                    occurrences[section_id],
                    position,
                    lines,
                    label=section.label if config.section_labels else "",
                    section_label=section.label,
                )
                position += 1
        add_music(len(section.lines))
    if config.copyright_slide:
        attribution = list(
            dict.fromkeys(
                filter(
                    None,
                    [
                        song.copyright,
                        ", ".join(song.authors),
                        ", ".join(song.publishers),
                        f"CCLI Song #{song.ccli_number}" if song.ccli_number else "",
                    ],
                )
            )
        )
        if attribution:
            add("copyright", 0, 0, [*attribution, "Created using ReChorder"], "copyright")
    if not slides:
        raise ValueError(
            "No slides to generate. For instrumental songs, enable Include non-lyrical sections"
        )
    if len(slides) > 10000:
        raise ValueError("Presentation exceeds 10,000 slides")
    presentation = Presentation(
        song_id=song.id,
        revision_id=song.revision_id,
        title=song.title,
        arrangement=order,
        config=config,
        slides=slides,
        ending_changes=changes,
    )
    presentation.content_hash = digest(
        presentation.model_dump(mode="json", exclude={"id", "content_hash"})
    )
    return presentation
