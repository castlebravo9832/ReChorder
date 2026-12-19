"""Build a public, static Cloudflare Pages upload without converter code or secrets."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
PAGES = {
    "index.html": "deploy/landing.html",
    "privacy/desktop/index.html": "frontend/public/privacy/index.html",
    "privacy/web/index.html": "frontend/web/public/privacy/web/index.html",
}
HEADERS = """/*
  X-Content-Type-Options: nosniff
  Referrer-Policy: no-referrer
  Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'
"""


def build():
    target = ROOT / "dist" / "rechorder-public-pages.zip"
    target.parent.mkdir(exist_ok=True)
    with ZipFile(target, "w", compression=ZIP_DEFLATED) as archive:
        for url, source in PAGES.items():
            archive.writestr(url, (ROOT / source).read_bytes())
        archive.writestr("_headers", HEADERS)
        archive.writestr("404.html", '<title>ReChorder</title><a href="/">Return to ReChorder</a>')
    print(target)


if __name__ == "__main__":
    build()
