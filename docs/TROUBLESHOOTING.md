# File support and troubleshooting

| Format | Extraction | Provenance | Limits |
| --- | --- | --- | --- |
| TXT | UTF-8/BOM, UTF-16 BOM, charset detection fallback | Line/paragraph | Ambiguous legacy encodings may require UTF-8 resave |
| CSV | Configurable title/section/lyrics columns, comma/semicolon/tab detection, quoted multiline cells | Source row | One song per file; split multi-song CSVs |
| RTF | striprtf paragraph and line extraction | Extracted paragraph | Complex layout/embedded objects not reproduced |
| DOCX | Paragraphs, line breaks, table cells | Paragraph index | Expanded ZIP ≤100 MB; no embedded code executed |
| PDF | pdfplumber selectable-text extraction over all pages | Page and extracted line | Text-based PDFs only; ≤500 pages; multi-column order may need correction |
| ChordPro | Text charts with directives and inline chords | Original chart and source columns | The shared `.pro` extension is accepted for text charts |
| PDF slides | Export one page per slide | Saved arrangement | Clear backgrounds become solid black or white |
| PPTX | Export only; editable text boxes | Presentation model | Check imported slides in the destination application |

All inputs must be ≤20 MB; extracted text must be ≤2 million characters. Repeated first/last page lines are removed heuristically when present on at least two pages and 60% of pages. Section headings and attribution markers are protected. This can remove a lyric line printed at the same edge on many pages; inspect the preview and original file, then correct the canonical sections. Scanned/empty pages report OCR as necessary; partially selectable PDFs import available text with page-specific warnings. OCR is not performed.

- **Python opens the Store or cannot run:** select an actual installed Python 3.12+ executable; use its full path to create the virtual environment. Do not replace the user's Python installation.
- **PowerShell blocks activation/npm.ps1:** activation is optional. Use `.venv\Scripts\python.exe`, `.venv\Scripts\ReChorder.exe`, and `npm.cmd`.
- **Frontend missing at `/`:** run `npm ci` and `npm run build` in `frontend`, then restart the service. `/docs` works without the frontend.
- **Port 8000 already in use:** stop the other instance or use `ReChorder serve --port 8001`. Same-origin mutations on that port are supported. The Vite development proxy uses 8000 unless its config is changed.
- **File malformed or OCR needed:** export an unlocked text copy or run your own OCR tool, then reimport. DOCX means `.docx`, not legacy `.doc`.
- **CSV cannot find a lyrics column:** use a column named `lyrics` or choose custom columns with the CLI. Column names are case sensitive. An error lists available headers.
- **Duplicate with changed content:** open the matching saved song, compare/correct the lyric sections, and save as a new revision. Unchanged duplicate imports reuse the saved revision and record duplicate history. Incoming changes do not replace revisions.
- **Song changed elsewhere:** reopen it, review your edits against the latest revision, then save. Use a single application process and never several workers against the same database.
- **Chord/text ambiguity:** one-letter `A` can be a chord or lyric; open **Extraction decisions** and correct the classification, then preview and apply the change. Chords are separate from lyric text. Whitespace columns are best-effort for PDF/DOCX extraction.
- **Long lyrics overflow:** check the reported word for a missing space or stray URL. Try reducing the point size. Preview the exported PPTX with the chosen font installed on the destination system.
- **Export permission error:** free disk space and check permissions on the application data directory. A failed write does not produce a success-history entry. Download/opening does not verify destination import.
- **Restore a backup:** stop the app; retain a copy of your existing application directory; extract `rechorder.sqlite3` (or `prolyrics.sqlite3` from an older backup), `settings.json`, and `exports/` into a new application-owned directory. Select it using `RECHORDER_DATA_DIR`. If export paths moved, update `exports.output_path` using DB Browser for SQLite to the new export directory, or regenerate/reexport. Do not copy a live database without its WAL. The SQLite backup ZIP already contains a consistent database snapshot.

## WorshipTools Presenter on Mac

If a PPTX import hangs, save any open Keynote work. Update Presenter to
[2026.1.16 or later](https://www.worshiptools.com/en-us/presenter/download/change-log)
for Keynote detection and PowerPoint import fixes. Open Keynote first and retry
the original deck. The older beta can quit Keynote after conversion.

For the December 15 pilot, `~/Library/Logs/Presenter/main.log` showed
PowerPoint unavailable and AppleScript error `-600` while launching Keynote.
The failure came before either deck opened. If it recurs, check the log near
the import time. For a workaround independent of either app, export
[PDF](EXPORT_IMPORT.md#pdf) and import under **Slides**.
