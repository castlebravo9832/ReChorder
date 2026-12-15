"""Canonical models. Imported source and presentation formatting remain separate."""

import hashlib
import json
import re
from typing import Literal
from uuid import UUID, uuid4

from pydantic import Field, field_validator, model_validator

from rechorder.core.documents import ProcessingReport
from rechorder.core.models_base import Model


def digest(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()


class Provenance(Model):
    source_type: str = "manual"
    source: str = ""
    page: int | None = None
    paragraph: int | None = None
    text: str = ""


class Chord(Model):
    symbol: str
    column: int = Field(ge=0)


class LyricLine(Model):
    text: str
    chords: list[Chord] = Field(default_factory=list)
    stanza: int = Field(default=0, ge=0)
    source_ids: list[str] = Field(default_factory=list)
    source_columns: list[int] = Field(default_factory=list)


class MusicalBlock(Model):
    id: str
    kind: Literal["chord_grid", "direction", "annotation"] = "chord_grid"
    text: str
    # Insert before this canonical lyric line; len(lines) means after the lyrics.
    before_line: int = Field(default=0, ge=0)
    source_ids: list[str] = Field(default_factory=list)


class Section(Model):
    id: str = Field(pattern=r"^[a-z][a-z0-9_-]*$", max_length=80)
    kind: str = "verse"
    label: str = "Verse"
    lines: list[LyricLine] = Field(default_factory=list, max_length=10000)
    content_type: Literal["lyrical", "instrumental", "mixed", "unknown"] = "lyrical"
    musical_blocks: list[MusicalBlock] = Field(default_factory=list, max_length=10000)


class Song(Model):
    id: UUID = Field(default_factory=uuid4)
    revision_id: UUID = Field(default_factory=uuid4)
    revision_number: int = 0
    content_hash: str = ""
    title: str = Field(min_length=1, max_length=300)
    alternate_titles: list[str] = Field(default_factory=list)
    ccli_number: str | None = None
    authors: list[str] = Field(default_factory=list)
    publishers: list[str] = Field(default_factory=list)
    copyright: str = ""
    licensing: dict[str, str] = Field(default_factory=dict)
    provenance: list[Provenance] = Field(default_factory=list)
    original_text: str = Field(default="", max_length=2_000_000)
    source_blob_hash: str | None = None
    processing: ProcessingReport | None = None
    sections: list[Section] = Field(default_factory=list, max_length=1000)
    arrangement: list[str] = Field(default_factory=list, max_length=1000)
    key: str | None = None
    bpm: float | None = Field(default=None, gt=0, le=400)
    time_signature: str | None = None

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Title cannot be blank")
        return value.strip()

    @field_validator("ccli_number")
    @classmethod
    def valid_ccli(cls, value: str | None) -> str | None:
        if not value:
            return None
        if not re.fullmatch(r"[0-9]{1,10}", value):
            raise ValueError("CCLI number must contain 1–10 digits")
        return value

    @model_validator(mode="after")
    def references_exist(self) -> "Song":
        ids = [section.id for section in self.sections]
        if len(ids) != len(set(ids)):
            raise ValueError("Section identifiers must be unique")
        if set(self.arrangement) - set(ids):
            raise ValueError("Arrangement references unknown sections")
        return self

    def canonical_content(self) -> dict:
        return self.model_dump(
            mode="json", exclude={"id", "revision_id", "revision_number", "content_hash"}
        )


class Theme(Model):
    name: str = "Midnight"
    font: str = Field(default="Arial", min_length=1, max_length=100)
    font_size: int = Field(default=36, ge=12, le=80)
    foreground: str = Field(default="#FFFFFF", pattern=r"^#[0-9a-fA-F]{6}$")
    background: str = Field(default="#111827", pattern=r"^#[0-9a-fA-F]{6}$")
    transparent_background: bool = False
    margin: float = Field(default=0.08, ge=0.02, le=0.25)
    alignment: Literal["left", "center", "right"] = "center"


class TransitionEnding(Model):
    section_id: str
    next_section_id: str
    last_line: str = Field(min_length=1, max_length=1000, pattern=r"^[^\r\n]+$")


class GenerationConfig(Model):
    lines_per_slide: int = Field(default=2, ge=1, le=12)
    preserve_stanzas: bool = False
    avoid_orphans: bool = True
    title_slide: bool = False
    copyright_slide: bool = True
    section_labels: bool = False
    remove_punctuation: bool = False
    remove_parentheticals: bool = False
    expand_contractions: bool = False
    capitalization: Literal["preserve", "upper", "lower", "sentence"] = "preserve"
    include_chords: bool = False
    include_non_lyrical: bool = False
    theme: Theme = Field(default_factory=Theme)
    # Break BEFORE a zero-based canonical line index, per section.
    manual_breaks: dict[str, list[int]] = Field(default_factory=dict)
    transition_endings: list[TransitionEnding] = Field(default_factory=list, max_length=1000)


class Slide(Model):
    id: UUID
    song_id: UUID
    revision_id: UUID
    section_id: str
    occurrence: int
    position: int
    lines: list[str]
    theme: Theme
    kind: Literal["lyrics", "title", "copyright", "instrumental"] = "lyrics"
    beat_offset: float | None = None
    notes: str = ""
    label: str = ""
    section_label: str = ""


class EndingChange(Model):
    visit_index: int
    source: Literal["chart", "manual"]
    lines: list[str]


class Presentation(Model):
    id: UUID = Field(default_factory=uuid4)
    song_id: UUID
    revision_id: UUID
    title: str
    arrangement: list[str]
    config: GenerationConfig
    slides: list[Slide]
    ending_changes: list[EndingChange] = Field(default_factory=list)
    content_hash: str = ""
