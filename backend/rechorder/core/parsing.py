"""Compatibility entry point for text sources."""

from rechorder.core.documents import SourceDocument, SourceLine
from rechorder.core.models import Song
from rechorder.core.processing import process_document
from rechorder.core.text_rules import chord_only, heading, normalize, transform

__all__ = ["chord_only", "heading", "normalize", "parse_song", "transform"]


def parse_song(text: str, title: str | None = None) -> Song:
    document = SourceDocument(
        lines=[
            SourceLine(id=f"line-{i + 1:06d}", text=line, paragraph=i + 1)
            for i, line in enumerate(text.replace("\r\n", "\n").replace("\r", "\n").split("\n"))
        ]
    )
    return process_document(document, original_text=text, title=title)
