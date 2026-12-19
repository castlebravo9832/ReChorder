"""Document conversion shared by the library and the request-only web API."""

import difflib
from pathlib import Path

from rechorder.core.chart_navigation import review_navigation
from rechorder.core.chordpro import parse_chordpro
from rechorder.core.documents import BlockOverride, ProcessingOptions, SourceDocument
from rechorder.core.extraction import LocalLyricModel
from rechorder.core.layout import reconstruct_pdf
from rechorder.core.models import Presentation, Song
from rechorder.core.parsing import parse_song
from rechorder.core.processing import direct_sheet, process_document
from rechorder.core.songselect import parse_songselect, songselect_format
from rechorder.exporters.pdf import PdfExporter
from rechorder.exporters.pptx import PptxExporter
from rechorder.exporters.propresenter import ProPresenterExporter
from rechorder.exporters.txt import TxtExporter
from rechorder.sources.files import Extraction


class Converter:
    def __init__(self, local_model: LocalLyricModel | None = None):
        self.local_model = local_model
        self.exporters = {
            "txt": TxtExporter(),
            "pptx": PptxExporter(),
            "pdf": PdfExporter(),
            "pro": ProPresenterExporter(),
        }

    def _process(self, document: SourceDocument, original_text: str) -> Song:
        if document.source_type == "chordpro":
            return parse_chordpro(document, original_text)
        if (
            self.local_model is None
            and document.source_type == "docx"
            and direct_sheet(document)[0]
        ):
            return process_document(document, original_text=original_text)
        local = parse_songselect(document, original_text)
        if local:
            return local
        if songselect_format(document):
            document = document.model_copy(deep=True)
            document.warnings.append(
                "SongSelect layout could not be fully parsed; this is a generic candidate. "
                "Check all pages against the original before saving."
            )
        if self.local_model is not None:
            song = self.local_model.extract(document, original_text=original_text)
            if song.original_text != original_text or song.processing is None:
                raise ValueError(
                    "Local model must preserve the original text and processing evidence"
                )
            song.processing.engine = "offline-model"
            return song
        return process_document(reconstruct_pdf(document), original_text=original_text)

    def file_song(self, extraction: Extraction) -> Song:
        song = self._process(extraction.document, extraction.text)
        if song.title == "Untitled song":
            song.title = Path(extraction.filename).stem
        song.provenance = extraction.provenance
        song.source_blob_hash = extraction.source_hash
        return song

    def review_candidate(
        self, current: Song, options: ProcessingOptions, overrides: dict[str, BlockOverride]
    ) -> dict:
        evidence = current.processing
        if evidence and evidence.engine not in {"offline-rules", "songselect"}:
            raise ValueError("Edit structured extraction results in the section editor")
        if evidence is None:
            evidence = parse_song(current.original_text).processing
        assert evidence is not None
        candidate = process_document(
            evidence.document,
            original_text=current.original_text,
            options=options,
            overrides=overrides,
        )
        baseline = process_document(
            evidence.document,
            original_text=current.original_text,
            options=evidence.options,
            overrides=evidence.overrides,
        )
        if evidence.engine == "songselect":
            assert candidate.processing is not None
            candidate.processing.engine = evidence.engine
            candidate.processing.version = evidence.version
            candidate.processing.warnings = list(
                dict.fromkeys([*candidate.processing.warnings, *evidence.warnings])
            )
            review_navigation(candidate)
        for field in (
            "title",
            "alternate_titles",
            "authors",
            "publishers",
            "ccli_number",
            "copyright",
            "licensing",
            "key",
            "bpm",
            "time_signature",
        ):
            if getattr(current, field) != getattr(baseline, field):
                setattr(candidate, field, getattr(current, field))
        candidate.id, candidate.revision_id = current.id, current.revision_id
        candidate.revision_number = current.revision_number
        candidate.provenance = current.provenance
        candidate.source_blob_hash = current.source_blob_hash

        return self._candidate(
            current,
            candidate,
            current.sections != baseline.sections or current.arrangement != baseline.arrangement,
        )

    @staticmethod
    def _candidate(current: Song, candidate: Song, manual_edits: bool) -> dict:

        def content(song: Song) -> str:
            metadata = f"Title: {song.title}\nAuthors: {', '.join(song.authors)}\nCCLI: {song.ccli_number or ''}\nKey/tempo/meter: {song.key or ''} / {song.bpm or ''} / {song.time_signature or ''}\nArrangement: {', '.join(song.arrangement)}\nCopyright: {song.copyright}\n"
            return metadata + "\n".join(
                f"[{section.id}] {section.content_type}\n"
                + "\n".join(
                    line.text
                    + (
                        "  [" + ", ".join(f"{c.symbol}@{c.column}" for c in line.chords) + "]"
                        if line.chords
                        else ""
                    )
                    for line in section.lines
                )
                + "\n"
                + "\n".join(
                    f"({block.kind}, before line {block.before_line}) {block.text}"
                    for block in section.musical_blocks
                )
                for section in song.sections
            )

        changes = list(
            difflib.unified_diff(
                content(current).splitlines(),
                content(candidate).splitlines(),
                fromfile="Current edited song",
                tofile="Proposed processing",
                lineterm="",
            )
        )
        return {
            "song": candidate.model_dump(mode="json"),
            "diff": "\n".join(changes),
            "manual_edits_detected": manual_edits,
            "saved": False,
        }

    def render(
        self,
        presentation: Presentation,
        format: str,
        delimiter: str,
        include_section_labels: bool,
        song: Song | None,
    ) -> bytes:
        if format not in self.exporters:
            raise ValueError("Choose TXT, PPTX, PDF or PRO for presentation export")
        exporter = self.exporters[format]
        if isinstance(exporter, TxtExporter):
            if song is None:
                raise ValueError("TXT export needs the matching song")
            payload = exporter.export(
                presentation,
                delimiter,
                include_section_labels=include_section_labels,
                section_names={section.id: section.label for section in song.sections},
            )
        else:
            payload = exporter.export(presentation, delimiter)
        return payload
