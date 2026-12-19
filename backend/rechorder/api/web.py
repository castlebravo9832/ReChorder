"""Stateless conversion entry point. Never mount desktop routes or initialize a library."""

import asyncio
import sys
from contextlib import suppress
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from rechorder.core.slide_fonts import FONT_FILES, installed_font

MAX_BYTES = 20 * 1024**2

MEDIA = {
    "txt": "text/plain",
    "pro": "application/octet-stream",
    "pdf": "application/pdf",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
}


async def body(request: Request, media: str) -> bytes:
    # Read the actual stream, including chunked requests. No multipart disk spool.
    if request.headers.get("content-type", "").split(";")[0].strip() != media:
        raise HTTPException(415, "Unexpected content type")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "Request exceeds 20 MiB")
        data.extend(chunk)
    return bytes(data)


# Use a fresh process per conversion. No pool retains the last request.
JOB_SECONDS = 15
MAX_JOBS = 2


async def execute(action: str, payload: bytes) -> Response:
    worker = await asyncio.create_subprocess_exec(
        sys.executable,
        "-B",
        "-m",
        "rechorder.api.web_worker",
        action,
        cwd=Path(__file__).resolve().parents[2],
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        async with asyncio.timeout(JOB_SECONDS):
            output, _ = await worker.communicate(payload)
    except TimeoutError:
        raise HTTPException(504, "Conversion timed out. Try a shorter document.") from None
    finally:
        if worker.returncode is None:
            with suppress(ProcessLookupError):
                worker.kill()
            await worker.wait()
    if worker.returncode:
        errors = {
            2: (422, "Check your song details and settings."),
            3: (
                400,
                "Check the file type and selectable text."
                if action == "extract"
                else "Check the arrangement and slide settings.",
            ),
            4: (413, "Conversion too large. Try a shorter song."),
            5: (400, "A word is too wide. Reduce the font size or edit the line."),
            6: (400, "No slides to generate. Check the lyrics or include non-lyrical sections."),
        }
        raise HTTPException(*errors.get(worker.returncode, (500, "Conversion failed.")))
    kind, _, content = output.partition(b"\n")
    if kind == b"json" and action != "export":
        return Response(content, media_type="application/json")
    fmt = kind.decode("ascii")
    if action != "export" or fmt not in MEDIA:
        raise HTTPException(500, "Conversion failed.")
    return Response(
        content,
        media_type=MEDIA[fmt],
        headers={"Content-Disposition": f'attachment; filename="slides.{fmt}"'},
    )


def create_app() -> FastAPI:
    slots = asyncio.Semaphore(MAX_JOBS)
    api = FastAPI(openapi_url=None)
    api.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "[::1]", "testserver"]
    )

    @api.middleware("http")
    async def protect(request: Request, call_next):
        try:
            origin = request.headers.get("origin")
            if request.method == "POST" and origin and origin != str(request.base_url).rstrip("/"):
                response = JSONResponse({"detail": "Unexpected request origin"}, status_code=403)
            else:
                response = await call_next(request)
        except Exception:
            # Never echo or log submitted content, filenames or validation inputs.
            response = JSONResponse({"detail": "Conversion failed"}, status_code=500)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "frame-ancestors 'none'; object-src 'none'; base-uri 'none'"
        )
        return response

    @api.get("/api/health")
    def health():
        return {"status": "ok"}

    @api.get("/api/presentation-fonts")
    def fonts():
        return {name: installed_font(name) is not None for name in FONT_FILES}

    async def job(request: Request, action: str):
        if slots.locked():
            raise HTTPException(
                429, "Server busy. Please retry shortly.", headers={"Retry-After": "2"}
            )
        async with slots:
            name = request.headers.get("x-filename", "lyrics.txt") if action == "extract" else ""
            if len(name) > 2048 or not name.isascii() or "\n" in name or "\r" in name:
                raise HTTPException(400, "Invalid filename.")
            try:
                async with asyncio.timeout(30):
                    payload = await body(
                        request,
                        "application/octet-stream" if action == "extract" else "application/json",
                    )
            except TimeoutError:
                raise HTTPException(408, "Upload timed out.") from None
            return await execute(action, name.encode("ascii") + b"\n" + payload)

    @api.post("/api/extract")
    async def extract(request: Request):
        return await job(request, "extract")

    @api.post("/api/import/review")
    async def review(request: Request):
        return await job(request, "review")

    @api.post("/api/preview")
    async def preview(request: Request):
        return await job(request, "preview")

    @api.post("/api/export")
    async def export(request: Request):
        return await job(request, "export")

    static = Path(__file__).resolve().parents[2] / "web_static"
    if static.is_dir():
        api.mount("/", StaticFiles(directory=static, html=True), name="converter")
    return api
