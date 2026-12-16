import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated
from urllib.parse import quote, urlsplit
from uuid import UUID

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import Field
from sqlalchemy.exc import IntegrityError
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from rechorder.config import LibraryLayout, Settings, data_directory
from rechorder.core.documents import BlockOverride, ProcessingOptions
from rechorder.core.extraction import LocalLyricModel
from rechorder.core.models import GenerationConfig, Model, Song
from rechorder.core.slide_fonts import FONT_FILES, installed_font
from rechorder.exporters.chordpro import export_chordpro
from rechorder.services import Application
from rechorder.sources.discovery import PROVIDERS, discover, songselect_lookup
from rechorder.sources.files import MAX_BYTES
from rechorder.storage.models import SourceRow
from rechorder.storage.repositories import ConflictError

logger = logging.getLogger("rechorder.api")


class EditRequest(Model):
    song: Song
    expected_revision: UUID


class GenerateRequest(Model):
    expected_revision: UUID | None = None
    config: GenerationConfig = Field(default_factory=GenerationConfig)
    arrangement: list[str] | None = Field(default=None, max_length=1000)


class ExportRequest(Model):
    format: str = "txt"
    delimiter: str = Field(default="\n\n", min_length=1, max_length=100)
    include_section_labels: bool = True


class TextRequest(Model):
    text: str = Field(min_length=1, max_length=2_000_000)
    title: str | None = None
    process_new: bool = False


class ReviewRequest(Model):
    song: Song
    options: ProcessingOptions = Field(default_factory=ProcessingOptions)
    overrides: dict[str, BlockOverride] = Field(default_factory=dict)


def create_app(
    root: Path | None = None,
    local_model: LocalLyricModel | None = None,
) -> FastAPI:
    service = Application(root or data_directory(), local_model=local_model)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        yield
        service.engine.dispose()

    app = FastAPI(title="ReChorder", version="0.1.0", lifespan=lifespan)
    app.state.service = service
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "[::1]", "testserver"]
    )

    @app.middleware("http")
    async def local_requests(request: Request, call_next):
        origin = request.headers.get("origin")
        if request.method not in {"GET", "HEAD", "OPTIONS"} and origin:
            parsed = urlsplit(origin)
            try:
                same_origin = (
                    parsed.netloc == request.headers.get("host")
                    and parsed.scheme == request.url.scheme
                )
                local_dev = parsed.hostname in {"localhost", "127.0.0.1"} and parsed.port == 5173
            except ValueError:
                same_origin = local_dev = False
            if not (same_origin or local_dev):
                return JSONResponse(
                    {"detail": "Cross-origin local filesystem access denied"}, status_code=403
                )
        content_length = request.headers.get("content-length")
        if content_length and (
            not content_length.isdecimal() or int(content_length) > MAX_BYTES + 1024 * 1024
        ):
            return JSONResponse({"detail": "Request exceeds upload size limit"}, status_code=413)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @app.exception_handler(ValueError)
    async def invalid(_request: Request, error: ValueError):
        status = 409 if isinstance(error, ConflictError) else 400
        return JSONResponse({"detail": str(error)}, status_code=status)

    @app.exception_handler(LookupError)
    async def missing(_request: Request, error: LookupError):
        return JSONResponse({"detail": str(error)}, status_code=404)

    @app.exception_handler(IntegrityError)
    async def conflict(_request: Request, _error: IntegrityError):
        return JSONResponse(
            {"detail": "A conflicting song or revision exists; reopen the song and retry"},
            status_code=409,
        )

    @app.exception_handler(OSError)
    async def storage_error(_request: Request, error: OSError):
        logger.error("storage_operation_failed", extra={"error_type": type(error).__name__})
        return JSONResponse(
            {
                "detail": "File operation failed. Check available disk space and directory permissions"
            },
            status_code=400,
        )

    @app.get("/api/health")
    def health():
        return {"status": "ok", "local": True}

    @app.get("/api/capabilities")
    def capabilities():
        return {
            "exporters": [e.capabilities.model_dump() for e in service.exporters.values()],
            "song_exports": ["chordpro"],
            "providers": list(PROVIDERS),
            "max_upload_bytes": MAX_BYTES,
        }

    @app.post("/api/import/preview")
    async def preview(
        file: Annotated[UploadFile, File()],
        mapping: Annotated[str, Form()] = "{}",
        process_new: Annotated[bool, Form()] = False,
    ):
        data = await file.read(MAX_BYTES + 1)
        await file.close()
        try:
            columns = json.loads(mapping)
            if not isinstance(columns, dict) or not all(
                isinstance(k, str) and isinstance(v, str) for k, v in columns.items()
            ):
                raise ValueError("CSV mapping must be a JSON object of column names")
        except json.JSONDecodeError as error:
            raise ValueError("CSV mapping must be valid JSON") from error
        return await run_in_threadpool(
            service.preview,
            data,
            file.filename or "upload.txt",
            columns,
            process_new=process_new,
        )

    @app.delete("/api/import/preview/{preview_id}", status_code=204)
    def discard_preview(preview_id: UUID):
        service.discard_preview(str(preview_id))
        return Response(status_code=204)

    @app.post("/api/import/text")
    def text_preview(body: TextRequest):
        return service.preview_text(body.text, body.title, process_new=body.process_new)

    @app.post("/api/songs")
    def save_song(song: Song):
        return service.save_import(song)

    @app.post("/api/songs/{song_id}/import-replacement")
    def replace_song(song_id: UUID, body: EditRequest):
        return service.save_import(
            body.song, replace_song_id=str(song_id), expected_revision=str(body.expected_revision)
        )

    @app.post("/api/songs/{song_id}/arrangement-preview")
    def preview_arrangement(song_id: UUID, body: EditRequest):
        return service.preview_arrangement(str(song_id), body.song, str(body.expected_revision))

    @app.post("/api/import/review")
    def review(body: ReviewRequest):
        return service.review_candidate(body.song, body.options, body.overrides)

    @app.post("/api/songs/{song_id}/reprocess")
    def reprocess(song_id: UUID, draft: Song | None = None):
        return service.reprocess(str(song_id), draft)

    @app.get("/api/songs")
    def songs(search: str = ""):
        return service.repository.list_songs(search)

    @app.get("/api/songs/{song_id}")
    def song(song_id: UUID, revision: UUID | None = None):
        return service.repository.get_song(str(song_id), str(revision) if revision else None)

    @app.put("/api/songs/{song_id}")
    def edit_song(song_id: UUID, body: EditRequest):
        return service.edit(str(song_id), body.song, str(body.expected_revision))

    @app.get("/api/songs/{song_id}/revisions")
    def revisions(song_id: UUID):
        return service.repository.revisions(str(song_id))

    @app.get("/api/songs/{song_id}/presentations")
    def presentations(song_id: UUID):
        return service.repository.presentations(str(song_id))

    @app.get("/api/songs/{song_id}/chordpro")
    def chart_download(song_id: UUID, revision: UUID | None = None):
        song = service.repository.get_song(str(song_id), str(revision) if revision else None)
        name = quote(song.title.replace("/", "_").replace(chr(92), "_") + ".chordpro", safe="")
        return Response(
            content=export_chordpro(song),
            media_type="text/plain",
            headers={"Content-Disposition": f"attachment; filename*=UTF-8''{name}"},
        )

    @app.get("/api/songs/{song_id}/source")
    def source(song_id: UUID, revision: UUID | None = None):
        song = service.repository.get_song(str(song_id), str(revision) if revision else None)
        with service.sessions() as session:
            blob = session.get(SourceRow, song.source_blob_hash) if song.source_blob_hash else None
            if blob is None:
                raise LookupError("No original file; this song was imported as text")
            return Response(
                content=blob.data,
                media_type="application/octet-stream",
                headers={
                    "Content-Disposition": "attachment; filename=original"
                    + Path(blob.filename).suffix
                },
            )

    @app.post("/api/songs/{song_id}/generate")
    def generate(song_id: UUID, body: GenerateRequest):
        return service.generate(
            str(song_id),
            body.config,
            body.arrangement,
            str(body.expected_revision) if body.expected_revision else None,
        )

    @app.post("/api/songs/{song_id}/presentation-preview")
    def presentation_preview(song_id: UUID, body: GenerateRequest):
        return service.preview_presentation(
            str(song_id),
            body.config,
            body.arrangement,
            str(body.expected_revision) if body.expected_revision else None,
        )

    @app.get("/api/presentations/{presentation_id}")
    def presentation(presentation_id: UUID):
        return service.repository.presentation(str(presentation_id))

    @app.delete("/api/presentations/{presentation_id}", status_code=204)
    def delete_arrangement(presentation_id: UUID):
        service.delete_arrangement(str(presentation_id))
        return Response(status_code=204)

    @app.post("/api/presentations/{presentation_id}/export")
    def export(presentation_id: UUID, body: ExportRequest):
        return service.export(
            str(presentation_id),
            body.format,
            body.delimiter,
            include_section_labels=body.include_section_labels,
        )

    @app.get("/api/exports/{export_id}/download")
    def download(export_id: UUID):
        path = service.export_path(str(export_id))
        return FileResponse(path, filename=path.name)

    @app.get("/api/history")
    def history():
        return service.history()

    @app.get("/api/presentation-fonts")
    def presentation_fonts():
        return {name: installed_font(name) is not None for name in FONT_FILES}

    @app.get("/api/library-layout")
    def library_layout():
        return service.library_layout()

    @app.put("/api/library-layout")
    def save_library_layout(body: LibraryLayout):
        return service.save_library_layout(body)

    @app.get("/api/settings")
    def settings():
        return service.settings()

    @app.put("/api/settings")
    def configure(body: Settings):
        service.configure(body)
        return body

    @app.get("/api/backup")
    def backup():
        return Response(
            service.backup(),
            media_type="application/zip",
            headers={"Content-Disposition": "attachment; filename=rechorder-backup.zip"},
        )

    @app.get("/api/songselect/{number}")
    def songselect(number: str):
        return songselect_lookup(number)

    @app.get("/api/discover/{provider}")
    def discovery(provider: str, query: str = ""):
        return discover(provider, query)

    static = Path(__file__).parents[1] / "static"
    if static.is_dir():
        app.mount("/", StaticFiles(directory=static, html=True), name="frontend")
    else:

        @app.get("/")
        def no_frontend():
            return {
                "message": "Build the frontend: cd frontend; npm install; npm run build",
                "api_docs": "/docs",
            }

    return app
