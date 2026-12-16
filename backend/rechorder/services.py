import difflib
import hashlib
import io
import re
import sqlite3
import threading
import zipfile
from pathlib import Path
from uuid import uuid4

from sqlalchemy import select

from rechorder.config import (
    LibraryLayout,
    Settings,
    database_file,
    load_settings,
    save_settings,
    stored_settings,
    write_settings,
)
from rechorder.core.chart_navigation import review_navigation
from rechorder.core.chordpro import parse_chordpro
from rechorder.core.documents import BlockOverride, ProcessingOptions, SourceDocument
from rechorder.core.extraction import LocalLyricModel
from rechorder.core.generation import generate
from rechorder.core.layout import reconstruct_pdf
from rechorder.core.matching import arrangement_order, match_song
from rechorder.core.models import GenerationConfig, Presentation, Song
from rechorder.core.parsing import parse_song
from rechorder.core.processing import direct_sheet, process_document
from rechorder.core.songselect import parse_songselect, songselect_format
from rechorder.exporters.pdf import PdfExporter
from rechorder.exporters.pptx import PptxExporter
from rechorder.exporters.propresenter import ProPresenterExporter
from rechorder.exporters.txt import TxtExporter
from rechorder.sources.files import extract_file
from rechorder.storage.database import create_database
from rechorder.storage.models import ExportRow, ImportRow, SourceRow
from rechorder.storage.repositories import ConflictError, Repository


class Application:
    def __init__(
        self,
        root: Path,
        local_model: LocalLyricModel | None = None,
    ):
        self.local_model = local_model
        self.root = root.resolve()
        self.engine, self.sessions = create_database(self.root)
        self.repository = Repository(self.sessions)
        self.lock = threading.RLock()
        self._uploads: dict[str, SourceRow] = {}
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

    def matching_conversions(self, document: SourceDocument, source_hash: str | None) -> list[dict]:
        candidates = [
            match
            for song in self.repository.latest_songs()
            if (match := match_song(document, source_hash, song))
        ]
        candidates.sort(key=lambda m: (m["priority"], m["similarity"]), reverse=True)
        for match in candidates[:5]:
            match["presentations"] = self.repository.presentations(match["song_id"])
            presentation_ids = {p["id"] for p in match["presentations"]}
            with self.sessions() as session:
                exports = (
                    session.scalars(
                        select(ExportRow).where(ExportRow.presentation_id.in_(presentation_ids))
                    ).all()
                    if presentation_ids
                    else []
                )
                match["exports"] = [
                    {
                        "id": e.id,
                        "format": e.format,
                        "download_url": f"/api/exports/{e.id}/download",
                    }
                    for e in exports
                    if Path(e.output_path).is_file()
                ]
        return candidates[:5]

    def preview_text(
        self,
        text: str,
        title: str | None = None,
        *,
        process_new: bool = False,
    ) -> dict:
        extraction = extract_file(text.encode("utf-8"), "pasted.txt")
        if not process_new:
            matches = self.matching_conversions(extraction.document, None)
            if matches:
                return {"decision": "match", "matches": matches}
        song = self._process(extraction.document, text)
        if title:
            song.title = title
        return {
            "song": song.model_dump(mode="json"),
            "extraction": {"text": text, "warnings": extraction.warnings},
        }

    def preview(
        self,
        data: bytes,
        filename: str,
        mapping: dict[str, str] | None = None,
        *,
        process_new: bool = False,
    ) -> dict:
        extraction = extract_file(data, filename, mapping)
        if not process_new:
            matches = self.matching_conversions(extraction.document, extraction.source_hash)
            if matches:
                return {"decision": "match", "matches": matches}
        song = self._process(extraction.document, extraction.text)
        if song.title == "Untitled song":
            song.title = Path(extraction.filename).stem
        song.provenance = extraction.provenance
        song.source_blob_hash = extraction.source_hash
        # Keep unsaved files out of the library and its backups.
        with self.lock:
            limit = 128 * 1024**2
            while sum(len(item.data) for item in self._uploads.values()) + len(data) > limit:
                self._uploads.pop(next(iter(self._uploads)))
            self._uploads[str(song.id)] = SourceRow(
                hash=extraction.source_hash, filename=extraction.filename, data=data
            )
        return {
            "song": song.model_dump(mode="json"),
            "extraction": extraction.model_dump(mode="json"),
        }

    def discard_preview(self, preview_id: str) -> None:
        with self.lock:
            self._uploads.pop(preview_id, None)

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

    def reprocess(self, song_id: str, draft: Song | None = None) -> dict:
        current = self.repository.get_song(song_id)
        if draft:
            if draft.id != current.id or draft.revision_id != current.revision_id:
                raise ConflictError("Song revision changed. Reopen before reprocessing")
            if (
                draft.original_text != current.original_text
                or draft.provenance != current.provenance
                or draft.source_blob_hash != current.source_blob_hash
            ):
                raise ValueError("Original source material is immutable")
            current = draft.model_copy(deep=True)
        if self.local_model is not None or (
            current.processing and current.processing.engine == "chordpro"
        ):
            with self.sessions() as session:
                blob = (
                    session.get(SourceRow, current.source_blob_hash)
                    if current.source_blob_hash
                    else None
                )
                if blob and Path(blob.filename).suffix.lower() != ".csv":
                    document = extract_file(blob.data, blob.filename).document
                elif current.processing:
                    document = current.processing.document
                else:
                    document = extract_file(
                        current.original_text.encode("utf-8"), "original.txt"
                    ).document
            candidate = self._process(document, current.original_text)
            candidate.id, candidate.revision_id = current.id, current.revision_id
            candidate.revision_number = current.revision_number
            candidate.provenance = current.provenance
            candidate.source_blob_hash = current.source_blob_hash
            if (
                current.processing
                and candidate.processing
                and candidate.processing.engine == "chordpro"
            ):
                reviewed = {(r.id, r.original) for r in current.processing.lines if r.accepted}
                for row in candidate.processing.lines:
                    row.accepted = (row.id, row.original) in reviewed
                ignored = {"id", "revision_id", "revision_number", "content_hash", "processing"}
                edited = current.model_dump(exclude=ignored) != candidate.model_dump(
                    exclude=ignored
                )
                return self._candidate(current, candidate, edited)
            return self._candidate(current, candidate, True)
        # Re-extract the immutable original; never use a previously generated export as the source.
        with self.sessions() as session:
            blob = (
                session.get(SourceRow, current.source_blob_hash)
                if current.source_blob_hash
                else None
            )
            if blob and Path(blob.filename).suffix.lower() == ".csv":
                # The canonical extraction retains mapped CSV columns; never guess a lost mapping.
                evidence_song = (
                    process_document(
                        current.processing.document, original_text=current.original_text
                    )
                    if current.processing
                    else parse_song(current.original_text)
                )
            elif blob:
                extraction = extract_file(blob.data, blob.filename)
                evidence_song = self._process(extraction.document, current.original_text)
            else:
                evidence_song = parse_song(current.original_text)
        assert evidence_song.processing is not None
        old_processing = current.processing
        retained = dict(evidence_song.processing.overrides)
        options = evidence_song.processing.options
        if old_processing:
            options = old_processing.options
            previous = {row.id: row.original for row in old_processing.lines}
            fresh = {row.id: row.original for row in evidence_song.processing.lines}
            retained.update(
                {
                    key: value
                    for key, value in old_processing.overrides.items()
                    if key in fresh and fresh[key] == previous.get(key)
                }
            )
            if set(old_processing.overrides) - set(retained):
                evidence_song.processing.document.warnings.append(
                    "Some prior review decisions no longer match the source; confirm the candidate before saving"
                )
        current.processing = evidence_song.processing
        result = self.review_candidate(current, options, retained)
        # Always show changes relative to the current manual edits, never commit them here.
        result["manual_edits_detected"] = bool(
            old_processing is None or result["manual_edits_detected"]
        )
        return result

    def save_import(
        self,
        song: Song,
        *,
        replace_song_id: str | None = None,
        expected_revision: str | None = None,
    ) -> dict:
        with self.lock:
            preview_id = str(song.id)
            upload = self._uploads.get(preview_id)
            if upload and upload.hash != song.source_blob_hash:
                raise ValueError("Original source material is immutable")
            source = song.provenance[0].source if song.provenance else "manual"
            if replace_song_id is not None:
                if not expected_revision:
                    raise ValueError("Select the existing song revision before overriding")
                existing = self.repository.get_song(replace_song_id)
                song = song.model_copy(update={"id": existing.id})
            saved, duplicate = self.repository.save_song(
                song, source=source, expected_revision=expected_revision, upload=upload
            )
            self.discard_preview(preview_id)
        return {"song": saved.model_dump(mode="json"), "duplicate": duplicate}

    def preview_arrangement(self, song_id: str, incoming: Song, expected_revision: str) -> dict:
        saved = self.repository.get_song(song_id)
        if str(saved.revision_id) != expected_revision:
            raise ConflictError("Song revision changed. Reopen the latest song before arranging")
        return {"arrangement": arrangement_order(incoming, saved)}

    def delete_arrangement(self, presentation_id: str) -> None:
        with self.lock:
            self.repository.delete_presentation(presentation_id)

    def edit(self, song_id: str, song: Song, expected_revision: str) -> Song:
        if str(song.id) != song_id:
            raise ValueError("Song ID cannot be changed")
        with self.lock:
            original = self.repository.get_song(song_id)
            if (
                song.original_text != original.original_text
                or song.source_blob_hash != original.source_blob_hash
                or song.provenance != original.provenance
            ):
                raise ValueError("Original source material is immutable; edit sections instead")
            saved, _ = self.repository.save_song(song, expected_revision=expected_revision)
        return saved

    def generate(
        self,
        song_id: str,
        config: GenerationConfig,
        arrangement: list[str] | None = None,
        expected_revision: str | None = None,
    ) -> Presentation:
        with self.lock:
            return self.repository.save_presentation(
                self.preview_presentation(song_id, config, arrangement, expected_revision)
            )

    def preview_presentation(
        self,
        song_id: str,
        config: GenerationConfig,
        arrangement: list[str] | None = None,
        expected_revision: str | None = None,
    ) -> Presentation:
        song = self.repository.get_song(song_id)
        if expected_revision and str(song.revision_id) != expected_revision:
            raise ConflictError("Song revision changed. Reopen the latest song before generating")
        return generate(song, config, arrangement)

    def export(
        self,
        presentation_id: str,
        format: str,
        delimiter: str = "\n\n",
        *,
        include_section_labels: bool = True,
    ) -> dict:
        with self.lock:
            return self._export(presentation_id, format, delimiter, include_section_labels)

    def _export(
        self,
        presentation_id: str,
        format: str,
        delimiter: str,
        include_section_labels: bool,
    ) -> dict:
        if format not in self.exporters:
            raise ValueError("Choose TXT, PPTX, PDF or PRO for presentation export")
        presentation = self.repository.presentation(presentation_id)
        exporter = self.exporters[format]
        if isinstance(exporter, TxtExporter):
            song = self.repository.get_song(
                str(presentation.song_id), str(presentation.revision_id)
            )
            payload = exporter.export(
                presentation,
                delimiter,
                include_section_labels=include_section_labels,
                section_names={section.id: section.label for section in song.sections},
            )
        else:
            payload = exporter.export(presentation, delimiter)
        export_id = str(uuid4())
        safe_title = re.sub(r"[^\w -]", "_", presentation.title)[:80].strip() or "song"
        directory = self.root / "exports"
        if directory.is_symlink() or not directory.resolve().is_relative_to(self.root):
            raise ValueError(
                "Export staging directory must be inside the application data directory"
            )
        self.check_export_directory(directory)
        directory.mkdir(exist_ok=True)
        path = directory / f"{safe_title}-{export_id}.{format}"
        file_hash = hashlib.sha256(payload).hexdigest()
        try:
            with path.open("xb") as stream:
                stream.write(payload)
            if hashlib.sha256(path.read_bytes()).hexdigest() != file_hash:
                raise OSError("Written file did not pass hash verification")
            with self.sessions.begin() as session:
                session.add(
                    ExportRow(
                        id=export_id,
                        presentation_id=presentation_id,
                        format=format,
                        output_path=str(path),
                        file_hash=file_hash,
                    )
                )
        except Exception:
            path.unlink(missing_ok=True)
            raise
        return {
            "id": export_id,
            "filename": path.name,
            "path": str(path),
            "file_hash": file_hash,
            "download_url": f"/api/exports/{export_id}/download",
        }

    def check_export_directory(self, directory: Path) -> None:
        for protected in stored_settings(self.root).protected_export_directories:
            if directory.resolve().is_relative_to(Path(protected).resolve()):
                raise ValueError("Choose an export directory outside the protected library path")

    def export_path(self, export_id: str) -> Path:
        with self.sessions() as session:
            row = session.get(ExportRow, export_id)
            if row is None:
                raise LookupError("Export not found")
            path = Path(row.output_path).resolve()
            if not path.is_relative_to(self.root / "exports") or not path.is_file():
                raise LookupError("Export file is no longer available")
            return path

    def history(self) -> dict:
        with self.sessions() as session:
            imports = session.scalars(
                select(ImportRow).order_by(ImportRow.created_at.desc()).limit(100)
            )
            exports = session.scalars(
                select(ExportRow).order_by(ExportRow.created_at.desc()).limit(100)
            )
            return {
                "imports": [
                    {
                        "id": r.id,
                        "song_id": r.song_id,
                        "source": r.source,
                        "duplicate": r.duplicate,
                        "created_at": r.created_at.isoformat(),
                    }
                    for r in imports
                ],
                "exports": [
                    {
                        "id": r.id,
                        "presentation_id": r.presentation_id,
                        "format": r.format,
                        "output_path": r.output_path,
                        "file_hash": r.file_hash,
                        "created_at": r.created_at.isoformat(),
                    }
                    for r in exports
                ],
            }

    def backup(self) -> bytes:
        with self.lock:
            return self._backup()

    def _backup(self) -> bytes:
        # SQLite backup API gives a consistent snapshot including committed WAL pages.
        with (
            self.lock,
            sqlite3.connect(database_file(self.root)) as source,
            sqlite3.connect(":memory:") as destination,
        ):
            source.backup(destination)
            database = destination.serialize()
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("rechorder.sqlite3", database)
            archive.writestr("settings.json", stored_settings(self.root).model_dump_json(indent=2))
            directory = self.root / "exports"
            if directory.exists():
                for path in directory.iterdir():
                    if path.is_file() and not path.is_symlink():
                        archive.write(path, "exports/" + path.name)
            archive.writestr(
                "README.txt",
                "Original imported files are stored in source_blobs. Restore only while ReChorder is stopped; update export paths if moving the data directory.",
            )
        return buffer.getvalue()

    def library_layout(self) -> LibraryLayout:
        return stored_settings(self.root).library_layout

    def save_library_layout(self, layout: LibraryLayout) -> LibraryLayout:
        with self.lock:
            stored = stored_settings(self.root)
            if stored.library_layout.version != layout.version:
                raise ConflictError("Library folders changed in another window. Please try again.")
            stored.library_layout = layout.model_copy(update={"version": layout.version + 1})
            write_settings(self.root, stored)
            return stored.library_layout

    def settings(self) -> Settings:
        return load_settings(self.root)

    def configure(self, settings: Settings) -> None:
        with self.lock:
            save_settings(self.root, settings)
