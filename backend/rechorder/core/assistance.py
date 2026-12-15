"""Optional local classifier contract. No model/runtime or automatic retrieval is configured."""

from typing import Protocol

from pydantic import Field

from rechorder.core.documents import Category, SourceDocument
from rechorder.core.models_base import Model


class ClassificationSuggestion(Model):
    source_id: str
    category: Category
    score: float = Field(ge=0, le=1)
    reason: str = Field(max_length=1000)


class LocalClassifier(Protocol):
    def suggest(self, document: SourceDocument) -> list[ClassificationSuggestion]:
        """Propose source classifications only; lyric rewriting is outside this contract."""
        ...


def validate_suggestions(
    document: SourceDocument, suggestions: list[ClassificationSuggestion]
) -> list[ClassificationSuggestion]:
    valid = {line.id for line in document.lines}
    ids = [suggestion.source_id for suggestion in suggestions]
    if len(ids) != len(set(ids)) or set(ids) - valid:
        raise ValueError("Classifier suggestions must reference unique existing source lines")
    return suggestions
