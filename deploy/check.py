"""Check a local running staging server using synthetic input and the standard library."""

import json
import sys
from time import monotonic
from urllib.request import ProxyHandler, Request, build_opener

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
client = build_opener(ProxyHandler({}))


def call(path, data=None):
    raw = isinstance(data, bytes)
    if not raw and data is not None:
        data = json.dumps(data).encode()
    req = Request(
        f"http://127.0.0.1:{PORT}" + path,
        data,
        headers={
            "Content-Type": "application/octet-stream" if raw else "application/json"
        },
    )
    with client.open(req, timeout=25) as response:
        assert not response.headers.get("Set-Cookie")
        assert response.headers["Cache-Control"] == "no-store"
        return response.read()


if __name__ == "__main__":
    start = monotonic()
    assert b"Web converter" in call("/")
    print(
        "Available fonts:",
        [k for k, v in json.loads(call("/api/presentation-fonts")).items() if v],
    )
    song = json.loads(
        call(
            "/api/extract",
            b"Staging check\n\nVerse 1\nThe morning rises\nA window opens",
        )
    )
    draft = {"song": song, "config": {}, "arrangement": song["arrangement"]}
    assert json.loads(call("/api/preview", draft))["slides"]
    for fmt, signature in {
        "txt": b"The morning",
        "pdf": b"%PDF",
        "pptx": b"PK",
        "pro": b"",
    }.items():
        output = call("/api/export", {**draft, "format": fmt})
        assert output and signature in output, fmt
    print("Staging checks passed in", round(monotonic() - start, 2), "seconds")
