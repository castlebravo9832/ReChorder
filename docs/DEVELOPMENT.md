# Development and testing

A standalone checkout supports the README startup instructions and frontend
checks. To run the private regression suite, install the development extra
with `.venv/bin/python -m pip install -e './backend[dev]'` inside the app folder.
Run the following from the full workspace root (the
folder containing `ReChorder/`, `ReChorder-tests/` and `ReChorder-lab/`):

```bash
ReChorder/.venv/bin/python -m pytest ReChorder-tests/backend -q -o cache_dir=ReChorder-tests/.pytest_cache
ReChorder/.venv/bin/python -m ruff check ReChorder/backend ReChorder-tests
ReChorder/.venv/bin/python -m ruff format --check ReChorder/backend ReChorder-tests
ReChorder/.venv/bin/python -m mypy --config-file ReChorder/backend/pyproject.toml ReChorder/backend/rechorder
cd ReChorder/frontend
npm run typecheck
npm run format:check
npm run build
```

Windows uses `ReChorder\.venv\Scripts\python.exe` and `npm.cmd`. The backend pytest
configuration also points to the external regression directory. All regression
fixtures and browser artifacts live under `ReChorder-tests/`. Tests use temporary
application data and never open the user's normal lyric library.

After building, run from the workspace root:

```bash
ReChorder/.venv/bin/python ReChorder-tests/browser/browser_smoke.py
```

The browser test uses installed Chrome. Alternatively install Playwright Chromium
and set `RECHORDER_BROWSER=chromium`. Screenshots and downloads are saved in
`ReChorder-tests/artifacts/`. Earlier artifacts were moved to its `previous/`
subdirectory. The test covers import, review, editing, revisions, arranging,
TXT/PPTX downloads, reopening and mobile layout.

`ReChorder-lab/` is a separate experiment environment. Its dependencies and models
are never imported by the application. See its README (private workspace, `ReChorder-lab/README.md`)
for dataset creation and benchmarking. Use its results to revise provisional
parsing assumptions; unit tests on original fixtures do not prove accuracy on real
SongSelect documents.

For UI development, run `ReChorder serve` and then `npm run dev` in `frontend/`.
Vite proxies `/api` to loopback port 8000. The production build goes to
`backend/rechorder/static`. The local server serves the compiled assets.

Keep applied database migrations immutable. Changes to revision/storage behavior
need migration and preservation tests. ProPresenter installation compatibility
still requires the real-instance checklist in `COMPATIBILITY.md`.
