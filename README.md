# ReChorder

visit: https://convert.rechorder.workers.dev/ for a free, preliminary demo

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

## Web converter

[Open the hosted converter](https://convert.rechorder.workers.dev/). It sends
submitted material to a server and keeps your draft in the current browser tab.
Download slides before refreshing. Use the desktop app for offline work and a saved library.
Keep the desktop server private.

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

1. Start on **Import**. Drop files or paste lyrics and click **Transcribe**. Expand **Extraction decisions** to inspect flagged lines. After saving one song from a batch, return to **Import** to review the next file. CSV uses the standard `title`, `section` and `lyrics` headers. Custom mappings are available via the CLI.
2. Save the reviewed song. In **Edit**, check its metadata, lyrics, musical passages and default arrangement. **Save song revision** is below the section cards. Use **Download saved arrangement as ChordPro** in the editor for an editable chart. Subsequent edits create immutable revisions.
3. In **Present**, drag a section from the bottom row into the top arrangement or click to append. Drag to reorder. Click an arranged section to move it, remove it or change its last line. Hover over an **ⓘ** to read the ending used for that visit.
4. Choose a font, capitalization and size (12–80 pt). The preview reflows as you adjust the size. Save church defaults such as **Arial, 72 pt, ALL CAPS** under **Settings**. Sentence case recognizes sacred names and titles.
5. Select text and background colors or open **Bg** and check **Clear background**. Check the preview and click **Save Lyric Slides**. Export TXT, PPTX, [PDF](docs/EXPORT_IMPORT.md#pdf) or [experimental PRO](docs/EXPORT_IMPORT.md#native-propresenter-experimental). Export starts a browser download immediately. The app also keeps the staged file in the library’s exports folder.
6. Import using the workflow in [Export and import](docs/EXPORT_IMPORT.md). Review the result in ProPresenter before use.
7. Search the song library by title or CCLI number and click a card to reopen a song. Use **+** to create a folder. Drag songs between folders or use the move arrow on a card. Removing a folder returns its songs to **Unfiled**. Expand **Recent imports** to reopen a song or **Recent exports** to download a slide file again.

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
- Local SongSelect file import. The separate developer API retains the manual source-link helpers.

File previews stay in memory until saved or discarded. The app keeps up to 128 MiB of pending uploads, evicting the oldest first. If a preview expires, import the file again. Saving stores the original in the local library with its song revision. Older databases may still contain unsaved previews from earlier builds.

## Compatibility and boundaries

The upgraded [document-processing pipeline](docs/TEXT_PROCESSING.md) retains PDF geometry, separates metadata/chords/lyrics, normalizes spacing, and exposes uncertain repairs in **Extraction decisions**. Existing songs can use **Reprocess original for review** without overwriting their revisions. The generator has independent **Include non-lyrical sections** and **Include chords** checkboxes.

A pilot tester successfully imported a ReChorder `.pro` export into ProPresenter. The exact version is unconfirmed. Test the file on your presentation computer before a service. Direct transfer into a ProPresenter library is planned for v1. [Compatibility and validation](docs/COMPATIBILITY.md)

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

## Windows desktop privacy policy

The [standalone page](frontend/public/privacy/index.html) opens offline from
Settings. Vite copies it to the desktop build. Use the
[public desktop policy](https://rechorder-pwf.pages.dev/privacy/desktop/) in Partner Center.
The [web converter](https://convert.rechorder.workers.dev/) has its own
[web policy](https://rechorder-pwf.pages.dev/privacy/web/).

## Feedback & Support

Set `feedbackFormUrl` to the Google Form responder URL and `contactEmail` to
the pilot support address in [frontend/src/support.ts](frontend/src/support.ts).
Both fields are optional and visible to testers. Rebuild the frontend and
repackage the pilot after editing. The local help dialog works with both
fields blank. It never sends song data or feedback automatically.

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

See [Format support and troubleshooting](docs/TROUBLESHOOTING.md) and [SongSelect and web sources](docs/SOURCES.md).
