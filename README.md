# ReChorder

this is some videcoded slope readme i will go and fix it later.

tl;dr for human readers:
Offline, accountless, free app. Generates worship slides for songs.

Accepted imports: Chord sheets (including CCLI SongSelect), lyric sheets (doc or pdf), text files. 

Implemented exports: PDF, PPTX, ProPresenter (.pro), text files. Compatible with WorshipTools Presenter.

ReChorder is an offline workspace for importing worship lyrics, reviewing song
sections and arranging slides. Export TXT, PPTX, PDF or experimental native
ProPresenter files. The app runs on your computer using Python, FastAPI, SQLite
and a React interface.

SongSelect charts and general PDFs follow separate deterministic extraction
paths. Both keep the original source available for review. See
[offline extraction](docs/EXTRACTION_MODES.md) for limits and supported formats.

For a standalone tester build, see [Packaging and distribution](docs/PACKAGING.md).
PyInstaller bundles Python and the built UI; testers need neither Python nor Node.

## Quick start

Install **Python 3.12+** and **Node.js 20.19+ or 22.12+**. Dependency installation requires internet access; ordinary local imports, editing, generation, and export work offline. Run commands from this `ReChorder` directory.

Windows PowerShell (activation is unnecessary):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ./backend
Set-Location frontend
npm.cmd ci
npm.cmd run build
Set-Location ..
.\.venv\Scripts\ReChorder.exe serve --open-browser
```

If `python` resolves to the Windows Store alias, use `py -3.12` or the full path to your installed Python executable for the first command.

macOS Terminal:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ./backend
cd frontend
npm ci
npm run build
cd ..
.venv/bin/ReChorder serve --open-browser
```

Open **http://127.0.0.1:8000**. API documentation: **http://127.0.0.1:8000/docs**. Stop with Ctrl+C. The built frontend is served by FastAPI; Node is only needed for building/development. Nothing is hosted externally.

## First presentation

1. Open **Import**, choose files or paste lyrics, and review the extracted sections. For CSV, set column mappings before choosing the file. Batch uploads have independent previews; save each reviewed song.
2. Correct metadata, lyric lines, chords, and default arrangement. Save the reviewed song. Use **Download saved arrangement as ChordPro** in the editor for an editable chart. Subsequent edits create immutable revisions.
3. In **Presentation**, drag a section from the bottom row into the top arrangement or click to append. Drag to reorder. Click an arranged section to move it, remove it or change its last line. Hover over an **ⓘ** to read the ending used for that visit.
4. Choose a font, capitalization and size (12–80 pt). The preview reflows as you adjust the size. Save church defaults such as **Arial, 72 pt, ALL CAPS** under **Settings**. Sentence case recognizes sacred names and titles.
5. Select text and background colors or choose **Clear background**. Check the preview and save the arrangement. Export TXT, PPTX, [PDF](docs/EXPORT_IMPORT.md#pdf) or [experimental PRO](docs/EXPORT_IMPORT.md#native-propresenter-experimental). Download to a chosen folder using your browser, or find the original staged file in the displayed application export directory.
6. Import using the workflow in [Export and import](docs/EXPORT_IMPORT.md). Review the result in ProPresenter before use.
7. Reopen a song from the dashboard; saved presentations, revisions, and downloads remain available.

When an import resembles a saved song, **Use existing song** opens it, **Create
new arrangement** starts with the saved sections, and **Override existing song**
saves a new revision after review. Manage saved versions of the slide order under
**Saved arrangements** in the song editor. During generation, optional
parenthetical and musical contraction cleanup applies to the displayed lyrics.
TXT exports include section headings by default. PPTX exports group slides by
section visit. For WorshipTools Presenter on Mac, select **PDF · fixed slides**
and import the download under **Slides**. Each page contains one slide.
[Presenter troubleshooting](docs/TROUBLESHOOTING.md#worshiptools-presenter-on-mac)

## Implemented

- Direct offline ChordPro file import and saved-revision chart download. [Supported chart features](docs/EXPORT_IMPORT.md#chordpro)
- TXT, mapped CSV, RTF, DOCX, and multi-page text PDF extraction with provenance, encoding detection, PDF page-edge cleanup, and OCR-needed reporting.
- Format-specific SongSelect chord/lyric parsing, PDF baseline/column reconstruction,
  generic deterministic fallback, and editable line classifications. Raw extracted
  spans and reconstruction links survive review, saving and reprocessing.
- Deterministic section/chord/footer parsing; one canonical section for repeated refrains; original document bytes and extracted text preserved.
- Arrangement expansion, width-aware two-line layout, orphan avoidance, per-section manual breaks, stable logical slide IDs, title/copyright slides, and reversible formatting.
- UTF-8 TXT, editable 16:9 PPTX, fixed-layout PDF and experimental ProPresenter file exports with unique filenames, hashes and history.
- Alembic-managed SQLite, duplicate checks, immutable revisions, optimistic editor conflicts, saved presentations, import/export history, and consistent database backups including original files and staged exports.
- Local web UI and CLI sharing the same import, editing and export services.
- Explicit SongSelect unavailable status, an official-adapter extension contract, source links, and authorized manual import.

## Compatibility and boundaries

The upgraded [document-processing pipeline](docs/TEXT_PROCESSING.md) retains PDF geometry, separates metadata/chords/lyrics, normalizes spacing, and exposes uncertain repairs in **Extraction decisions**. Existing songs can use **Reprocess original for review** without overwriting their revisions. The generator has independent **Include non-lyrical sections** and **Include chords** checkboxes.

The MVP produces files for manual import. Direct export to ProPresenter is planned for v1. [Compatibility and validation](docs/COMPATIBILITY.md)

## CLI

Use `.venv\Scripts\ReChorder.exe` on Windows or `.venv/bin/ReChorder` on macOS in place of `ReChorder` below:

```bash
ReChorder import my-song.txt                 # preview only
ReChorder import my-song.txt --save          # explicit reviewed commit
ReChorder import first.pdf second.docx --save               # batch
ReChorder import song.csv --lyrics-column Words --section-column Part
ReChorder import song.chordpro                              # preview the structured chart
ReChorder songs chordpro <song-id>                          # print the saved chart
ReChorder songs list --search Morning
ReChorder songs show <song-id>
ReChorder songs revisions <song-id>
ReChorder songs edit <song-id> edited-song.json              # use show output as basis
ReChorder generate <song-id> --lines 4 --arrangement verse1,chorus1,verse2,chorus1,bridge,chorus1
ReChorder export <presentation-id> --format pptx
ReChorder export <presentation-id> --format pdf
ReChorder export <presentation-id> --format txt --output-directory ./staging
ReChorder open-exports
ReChorder history
ReChorder backup ./rechorder-backup.zip
ReChorder serve
```

CLI errors return a nonzero exit code. Output is JSON for inspectable commands. CLI and UI use the same application services.

## Data and development

Data defaults to `~/.rechorder`. Set `RECHORDER_DATA_DIR` before starting to select
another local library. On upgrade, if the new default folder is absent, the
app continues using an existing `~/.prolyrics` library in place. Both database
filenames work. An explicit `RECHORDER_DATA_DIR` takes priority over the legacy
`PROLYRICS_DATA_DIR` setting. Migrations run on startup and settings are saved atomically.
Exports use unique filenames. Existing libraries are never deleted by the cleanup.
The application bundles no third-party lyrics or experimental model weights.

Regression tests and their fixtures live in `../ReChorder-tests/`; research scripts,
datasets and models live in `../ReChorder-lab/`. Neither directory is packaged as
part of the application.

See [Architecture and data model](docs/ARCHITECTURE.md), [Development/testing](docs/DEVELOPMENT.md), [Validation results](docs/VALIDATION.md), [Format matrix and troubleshooting](docs/TROUBLESHOOTING.md), [SongSelect and web sources](docs/SOURCES.md), and [Implementation plan](docs/IMPLEMENTATION_PLAN.md).
