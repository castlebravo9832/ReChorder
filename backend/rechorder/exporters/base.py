from abc import ABC, abstractmethod

from rechorder.core.models import Model, Presentation, Slide


class Capabilities(Model):
    format: str
    features: list[str]
    unsupported_features: list[str]
    editable: bool
    validation: str


class Exporter(ABC):
    capabilities: Capabilities

    @abstractmethod
    def export(self, presentation: Presentation, delimiter: str = "\n\n") -> bytes:
        """Serialize and validate a portable file."""


def section_name(slide: Slide) -> str:
    """Use the saved display label, including a fallback for old snapshots."""
    return (
        slide.section_label
        or slide.label
        or {
            "title": "Title",
            "copyright": "Attribution",
        }.get(slide.kind, slide.section_id.replace("_", " ").title())
    )
