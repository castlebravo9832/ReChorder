import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, copy_metadata

root = Path(SPECPATH).parent
package = root / "backend" / "rechorder"
if not (package / "static" / "index.html").is_file():
    raise SystemExit("Build the frontend first: cd frontend && npm ci && npm run build")

a = Analysis(
    [str(root / "packaging" / "launcher.py")],
    pathex=[str(root / "backend")],
    datas=[
        (str(package / "exporters" / "schemas"), "rechorder/exporters/schemas"),
        *copy_metadata("protobuf"),
        *copy_metadata("reportlab"),
        (str(package / "static"), "rechorder/static"),
        (str(package / "storage" / "migrations"), "rechorder/storage/migrations"),
        (str(root / "LICENSE"), "licenses/ReChorder"),
        *collect_data_files("pdfminer", includes=["cmap/*.pickle.gz"]),
        *collect_data_files("docx"),
        *collect_data_files("pptx"),
        *copy_metadata("rechorder", recursive=True),
    ],
    hiddenimports=["uvicorn.logging", "uvicorn.loops.asyncio", "uvicorn.protocols.http.h11_impl",
                   "uvicorn.lifespan.on", "sqlalchemy.dialects.sqlite", "multipart"],
    excludes=["httpx", "httpcore", "pymupdf", "fitz", "torch", "transformers", "sklearn", "tensorflow", "playwright", "pytest", "tkinter"],
    noarchive=False,
)
# Editable and local wheel installs can expose the developer's absolute checkout path.
a.datas = [entry for entry in a.datas if Path(entry[0]).name != "direct_url.json"]
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [], exclude_binaries=True, name="ReChorder", console=True,
    strip=False, upx=False,
    codesign_identity=os.environ.get('RECHORDER_CODESIGN_IDENTITY') or None,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="ReChorder")
