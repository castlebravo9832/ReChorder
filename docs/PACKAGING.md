# Packaging and pilot distribution

Use **PyInstaller one-folder** for this MVP. It fits the existing local Python
server and browser UI without a second desktop framework. The executable includes
Python, native PDF/XML dependencies, SQLite migrations, Office templates and the
compiled frontend. For experimental native export it also includes the
protobuf runtime, the presentation descriptor and its MIT license. See
[descriptor provenance](COMPATIBILITY.md). Node, a Python installation, model weights and internet access
are unnecessary for ordinary use. `ReChorder-lab/`, `ReChorder-tests/`, the worship
documents and user libraries are not included.

One-folder builds are easier to diagnose and avoid one-file extraction at every
launch. Keep the executable and `_internal` together; zip the entire output folder.
PyInstaller is not a cross-compiler: build and test separately on each target OS
and CPU architecture. An Apple Silicon build is not a Windows or Intel Mac build.
See [PyInstaller operating modes](https://pyinstaller.org/en/stable/operating-mode.html).

## PDF reader and distribution — 2026-12-06

The frozen app uses pdfplumber, pdfminer.six and the transitive PDFium wheel.
The spec collects PDF character maps and excludes PyMuPDF and its fitz alias.
Use the build extra for distributions. The development extra installs PyMuPDF
for generating PDF fixtures. Rebuild older pilot bundles before distribution.
See the reader migration report (private workspace, `ReChorder-lab/PDF_READER_MIGRATION.md`).

The December 15 Apple Silicon build excludes the PyMuPDF runtime even though
its version appears in the build environment inventory. Review the LGPL
libiconv code inside lxml and the licensing of the bundled Schematron resources
before distributing a binary. [Upstream notices](https://github.com/lxml/lxml/blob/master/LICENSES.txt)

## Build

Before building, set the optional Google Form responder URL and contact
address in `frontend/src/support.ts`. Blank entries stay hidden. The three
interface fonts ship locally with their OFL notices in the licenses folder.

Run from the main `ReChorder/` app folder, with Python 3.12+ and the README's Node
version installed. Use a clean build environment, never the research environment.
Dependency installation and `npm ci` require internet. The frontend lockfile is
honored; resolved Python/build versions are recorded in `build-environment.txt` in
the output. Python ranges are not a cross-platform lockfile: archive the tested
environment record for each release and revalidate dependency upgrades.

macOS/Linux:

```bash
python3 -m venv .build-venv
.build-venv/bin/python -m pip install './backend[build]'
.build-venv/bin/python packaging/build.py
```

Windows PowerShell:

```powershell
py -3.12 -m venv .build-venv
.\.build-venv\Scripts\python.exe -m pip install './backend[build]'
.\.build-venv\Scripts\python.exe packaging\build.py
```

`packaging/build.py` installs locked frontend dependencies, checks TypeScript,
builds static assets and invokes `packaging/ReChorder.spec`. It writes the portable
folder to `dist/ReChorder/`, with tester instructions and a build environment record.
It replaces a previous bundle there; it never opens or modifies the user's library.
Do not move the executable out of that directory. macOS gets a
`Start ReChorder.command` launcher; Windows users open `ReChorder.exe`.

Starting without arguments opens the browser on an OS-assigned loopback port.
Opening waits for server startup. The terminal shows the URL if automatic browser
opening fails. Closing the browser leaves the server running; Ctrl+C in the terminal
stops it. This is intentionally a console-based pilot, not yet a native `.app`, tray
application, installer or automatic updater. Launch only one copy per library.
Explicit CLI commands remain available, e.g. `ReChorder serve --port 8000`.

New libraries use `~/.rechorder`. With no new default folder, upgrades continue
using the existing `~/.prolyrics` library in place. Set `RECHORDER_DATA_DIR` to
select a particular library. Bundle resources use paths relative to Python modules, compatible
with PyInstaller's [runtime resource handling](https://pyinstaller.org/en/stable/runtime-information.html).
No schema migration is required for the additive layout evidence; normal Alembic
startup migrations are included for fresh and existing databases.

## Verify the artifact

These checks require the private test directory. Run from the full workspace root with development dependencies installed.

```bash
ReChorder/.venv/bin/python -m pytest ReChorder-tests/backend -q
ReChorder/.venv/bin/python ReChorder-tests/browser/browser_smoke.py
ReChorder/.venv/bin/python ReChorder-tests/packaging/smoke.py ReChorder/dist/ReChorder/ReChorder
```

Windows uses `.venv\Scripts\python.exe` and `dist\ReChorder\ReChorder.exe`.
The frozen smoke test runs the actual executable from an unrelated working directory
with a temporary library. It checks UI assets, migrations, SongSelect PDF layout,
DOCX/RTF import, save/reprocess, TXT/PPTX/PDF/PRO export and reopening after restart.
The browser test additionally checks SongSelect line correction and retained parser
identity. Neither uses your normal library or third-party lyric fixtures.

Before giving the artifact to testers:

1. Test the extracted bundle on a clean machine of each supported OS/architecture
   without Python/Node installed, including a path with spaces and non-ASCII text.
   Disconnect internet and exercise import, correction, saving and both exporters.
2. Verify startup/quit, backups and reopening an existing library. Check actual
   SongSelect examples against the originals, particularly section order and credits.
   The parser still requires human review; outlined/scanned bodies need future OCR.
3. Decide signing and installer presentation. For a smooth macOS download experience,
   prepare Developer ID signing and Apple notarization; the locally generated ad-hoc
   signature is not notarization. Windows builds also need clean-machine testing,
   and signing improves publisher identification. No signing keys are stored here.
   See [PyInstaller macOS signing](https://pyinstaller.org/en/stable/feature-notes.html#macos-binary-code-signing).
4. Review the shipped Python wheels, native libraries and their redistribution notices,
   including PDFium and its third-party components, for the target platform.
5. Archive the tested build record and source revision, include notices/source
   materials, then zip the entire folder. Do not add test songs, credentials,
   private libraries or research downloads to the distribution.

The spec preserves installed Python dependency metadata (including supplied
license files), and the build copies frontend runtime licenses. These files do
not replace a review of all redistributed native dependency terms.
