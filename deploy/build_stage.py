"""Build an allowlisted Linux staging archive after npm ci. No credentials or wheel binaries."""

import hashlib
import subprocess
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build():
    subprocess.run(["npm", "run", "build:web"], cwd=ROOT / "frontend", check=True)
    package = ROOT / "backend/rechorder"
    files = {}
    for name in (
        "__init__.py",
        "conversion.py",
        "api/__init__.py",
        "api/web.py",
        "api/web_worker.py",
    ):
        files[f"rechorder/{name}"] = package / name
    for subdir in ("core", "sources", "exporters"):
        for path in (package / subdir).glob("*.py"):
            if path.name in {"matching.py", "discovery.py"}:
                continue
            files[f"rechorder/{subdir}/{path.name}"] = path
    for name in ("LICENSE", "presentation-7.16.2.pb"):
        rel = f"exporters/schemas/{name}"
        files[f"rechorder/{rel}"] = package / rel
    static = ROOT / "backend/web_static"
    files["web_static/privacy/web/index.html"] = static / "privacy/web/index.html"
    files["web_static/index.html"] = static / "index.html"
    for asset in (static / "assets").iterdir():
        if asset.suffix not in {".js", ".css", ".woff", ".woff2"}:
            raise ValueError(f"Review unexpected asset {asset.name}")
        files[f"web_static/assets/{asset.name}"] = asset
    for name in ("requirements-arm64.lock", "rechorder-web.service", "check.py"):
        files[name] = ROOT / "deploy" / name
    files["LICENSE"] = ROOT / "LICENSE"
    for module in (
        "react",
        "react-dom",
        "scheduler",
        "@fontsource/alata",
        "@fontsource-variable/instrument-sans",
        "@fontsource-variable/red-hat-mono",
    ):
        files[f"notices/{module.split('/')[-1]}.txt"] = (
            ROOT / "frontend/node_modules" / module / "LICENSE"
        )
    target = ROOT / "dist" / "rechorder-private-stage.tar.gz"
    target.parent.mkdir(exist_ok=True)
    with tarfile.open(target, "w:gz") as tar:
        for name, path in sorted(files.items()):
            if (
                not path.is_file()
                or path.is_symlink()
                or not path.resolve().is_relative_to(ROOT)
            ):
                raise ValueError(f"Bad staging input {path}")
            info = tar.gettarinfo(str(path), arcname=name)
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            info.mode = 0o644
            with path.open("rb") as src:
                tar.addfile(info, src)
    print(target, hashlib.sha256(target.read_bytes()).hexdigest())


if __name__ == "__main__":
    build()
