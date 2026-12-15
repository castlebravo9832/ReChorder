"""Lossless extraction evidence and reviewable processing decisions."""

from typing import Literal

from pydantic import Field

from rechorder.core.models_base import Model

Category = Literal[
    "blank",
    "title",
    "authors",
    "metadata",
    "copyright",
    "heading",
    "lyrics",
    "chords",
    "direction",
    "furniture",
    "unknown",
]


class TextSpan(Model):
    text: str
    start_column: int = 0
    bbox: tuple[float, float, float, float] | None = None
    font: str | None = None
    size: float | None = None
    baseline: float | None = None
    # Verified characters keyed by offsets in the original decoded span.
    recovered_glyphs: dict[int, str] = Field(default_factory=dict)


class SourceLine(Model):
    id: str
    text: str
    page: int | None = None
    paragraph: int | None = None
    block: int | None = None
    bbox: tuple[float, float, float, float] | None = None
    page_width: float | None = None
    page_height: float | None = None
    spans: list[TextSpan] = Field(default_factory=list)
    # Marks heuristic page furniture without deleting it from the document.
    repeated_edge: bool = False
    region: str | None = None


class LayoutLink(Model):
    """One reconstructed span's location in the immutable extracted evidence."""

    line_id: str
    start: int
    end: int
    source_id: str
    source_start: int
    source_end: int


class LayoutAnalysis(Model):
    version: str = "geometry-1"
    route: str
    songselect_recovery: bool = False
    source_lines: list[SourceLine]
    links: list[LayoutLink] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class SourceDocument(Model):
    filename: str = ""
    source_type: str = "text"
    encoding: str | None = None
    encoding_uncertain: bool = False
    warnings: list[str] = Field(default_factory=list)
    lines: list[SourceLine] = Field(default_factory=list)
    layout: LayoutAnalysis | None = None


class ProcessingOptions(Model):
    collapse_spaces: bool = True
    repair_syllables: bool = False
    join_pdf_wraps: bool = False
    infer_pdf_stanzas: bool = False


class BlockOverride(Model):
    category: Category | None = None
    text: str | None = Field(default=None, max_length=10000)
    accepted: bool = True


class ReviewLine(Model):
    id: str
    source_id: str
    source_start: int = 0
    original: str
    text: str
    category: Category
    confidence: float = Field(ge=0, le=1)
    reasons: list[str] = Field(default_factory=list)
    changes: list[str] = Field(default_factory=list)
    needs_review: bool = False
    accepted: bool = False
    suggestion: str | None = None
    # Each canonical character maps back to a column in the original extracted line.
    source_columns: list[int] = Field(default_factory=list)


class ProcessingReport(Model):
    version: str = "2.0"
    # Historical engine labels remain readable in immutable saved revisions.
    engine: str = "offline-rules"
    model: str | None = None
    document: SourceDocument
    options: ProcessingOptions = Field(default_factory=ProcessingOptions)
    overrides: dict[str, BlockOverride] = Field(default_factory=dict)
    lines: list[ReviewLine] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
