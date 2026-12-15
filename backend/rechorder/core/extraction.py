"""Shared contract for a future specialized, in-process lyric model."""

from typing import Protocol

from rechorder.core.documents import SourceDocument
from rechorder.core.models import Song


class LocalLyricModel(Protocol):
    def extract(self, document: SourceDocument, *, original_text: str) -> Song:
        """Run using installed local weights.

        Return canonical sections, arrangement and a ProcessingReport. Preserve source IDs.
        The current app uses deterministic rules until an implementation is supplied.
        """
        ...
