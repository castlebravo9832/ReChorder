from rechorder.core.models import Presentation
from rechorder.exporters.base import Capabilities, Exporter


class TxtExporter(Exporter):
    capabilities = Capabilities(
        format="txt",
        features=["slide delimiters", "Unicode lyrics", "section labels"],
        unsupported_features=[
            "fonts",
            "backgrounds",
            "native slide IDs",
        ],
        editable=True,
        validation="UTF-8 decoding and exact slide delimiter round-trip",
    )

    def export(
        self,
        presentation: Presentation,
        delimiter: str = "\n\n",
        *,
        include_section_labels: bool = True,
        section_names: dict[str, str] | None = None,
    ) -> bytes:
        if not delimiter or len(delimiter) > 100:
            raise ValueError("Slide delimiter must contain 1–100 characters")
        blocks = []
        seen: set[tuple[str, int]] = set()
        for slide in presentation.slides:
            label = ""
            key = slide.section_id, slide.occurrence
            if include_section_labels and slide.kind == "lyrics" and key not in seen:
                label = (
                    slide.section_label
                    or slide.label
                    or (section_names or {}).get(slide.section_id, "")
                )
                seen.add(key)
            blocks.append("\n".join(([label] if label else []) + slide.lines))
        if any(delimiter in block for block in blocks):
            raise ValueError("Slide delimiter also occurs inside a slide; choose another delimiter")
        payload = delimiter.join(blocks).encode("utf-8")
        if payload.decode("utf-8").split(delimiter) != blocks:
            raise ValueError("TXT slide validation failed")
        return payload
