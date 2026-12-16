# Export and import

In **Present**, choose **Save Lyric Slides**, select the file format and click **Export**. The browser starts the download. **Recent exports** lists the last three files for repeat downloads.

Presentation exports are staged under `~/.rechorder/exports` (or `RECHORDER_DATA_DIR/exports`). Unique filenames contain an export UUID. The application serializes the file, validates it, writes without overwriting, checks the SHA-256 of the result, then records success. File export is distinct from successful import into ProPresenter.

## ChordPro

Choose a local `.chordpro`, `.cho`, `.chopro`, `.crd` or text ChordPro `.pro` file in **Import**. Save the reviewed chart, then use **Download saved arrangement as ChordPro** in the song editor. The download reads the displayed saved revision and expands its default arrangement, including repeats. Save draft edits first if you want them included. Slide formatting and presentation generation are independent. For the byte-for-byte input, use **Download original document**.

The reader supports inline chord symbols, blank-line stanzas, title, credits, key, time, numeric tempo, verse/chorus/bridge environments and common aliases, simple section headings and `{chorus}` recalls. Unsupported directives and blocks such as tablature, images and grid environments remain in the source and produce review warnings. Imported credits share the Song authors field. The normalized export uses author metadata, emits custom section roles as labeled verses and writes complex musical directions as comments. It excludes document layout, unsupported source directives and unused sections outside the saved arrangement. Interoperability with other chart editors is pending. [ChordPro directive specification](https://www.chordpro.org/chordpro/chordpro-directives/)

The chart download streams directly from `GET /api/songs/{song_id}/chordpro?revision={revision_id}`. The revision parameter is optional and defaults to the latest saved revision. The CLI equivalent is `ReChorder songs chordpro SONG_ID --revision REVISION_ID` and writes UTF-8 chart text to stdout in a UTF-8 terminal. Staging and export history below apply to generated presentations.

## TXT

Default output is UTF-8 without BOM. Each slide's lyric lines are separated by newlines. **Two newlines (`\n\n`) separate slides.** New pilot decks compact blank stanza lines before laying out slides. A custom delimiter is supported, and exporters reject delimiters also present in slide content. A section heading appears on the first lyric slide of each occurrence by default, including repeated choruses. Clear **Include TXT section headings** or use the CLI option `--no-section-labels` to omit them. This export option is independent of the slide theme and preview's section-label setting.

In ProPresenter, choose the text import workflow, select UTF-8 if asked, set new slides at blank lines, and disable further fixed-line splitting when available. Confirm the import preview exactly matches ReChorder' slide count and order. Version-specific labels/options vary and remain unverified; if the installed importer requires another delimiter, set that delimiter explicitly and test it. Do not use a fixed line-count import option blindly on presentations containing short repeated sections, title slides, or copyright slides.

TXT carries lyrics/labels/breaks, not style, notes, IDs, or timing. Apply a ProPresenter theme during or after import. Import into a test library first.

## PDF

Save the arrangement and choose **PDF · fixed slides** or run
`ReChorder export PRESENTATION_ID --format pdf`. The PDF contains one 960 × 540
point page per slide and a bookmark for each section visit. ReportLab embeds
subsets of supported local TrueType fonts. A missing font uses a standard PDF
font. Long text can wrap or shrink within its page. Export checks page count,
dimensions and text order without changing the saved arrangement.

WorshipTools Presenter on Mac accepts PDFs under [Slides](https://www.worshiptools.com/help/thread/6210311841382400?page=1).
Its image conversion loses transparency, editable text and bookmarks. For clear
slides the PDF uses black or white behind the text, whichever gives higher
contrast. Solid backgrounds keep their saved colors.
[Presenter troubleshooting](TROUBLESHOOTING.md#worshiptools-presenter-on-mac)

## PPTX

PowerPoint groups the slides by section visit, using the song's section labels
as the group names. Each repeat gets its own group. Title and attribution have
their own groups when present. The attribution slide includes
**Created using ReChorder** in newly generated arrangements.

Output uses a 13⅓ × 7½-inch 16:9 page and editable text boxes. Font size is in points. Margins are fractions of page dimensions. Font, text/background color, alignment, title/copyright, and optional labels are preserved. The exporter reopens its generated deck and verifies each slide's text and the slide count. Lyric slides use the selected family and point size. Fonts are referenced by name, with no font files embedded. Long credits, titles and cues may use a smaller size. TXT preserves breaks without font styling. Check visual fit in the destination application, especially when it substitutes a font.

Use the installed version's PowerPoint import workflow. Requirements and the resulting objects vary; the PPTX's editable text does not guarantee editable lyric objects in ProPresenter. Check visual output on the actual destination system, especially font substitution. The pilot operator reports normalized font sizes on PPTX import.

**Clear background** writes a PowerPoint no-fill background. A viewer may
still show a white canvas. Choose a contrasting text color for that destination.

## Native ProPresenter (experimental)

From **Present**, save the arrangement, select **PRO · ProPresenter
(experimental)**, then export and download the file. The CLI supports
`ReChorder export PRESENTATION_ID --format pro`. Use the presentation file
import workflow in an isolated ProPresenter library. Check both preview and
audience output with the intended font installed and no theme override.

The file carries editable RTF, font size and family, text color and alignment,
the preview's 960 × 540 dimensions, fixed bounds and disabled font auto-scaling.
For example, a 72 pt lyric stays 72 in both the native font and RTF data.
Titles, cue slides and attribution retain their independently fitted sizes.
The group order includes every visit, even when repeated choruses have different
endings. Enabling visible section labels adds separate text boxes.
Clear slides omit the background fill. The preview checkerboard stays in the UI.

This creates a standalone file. It never modifies a ProPresenter library.
Native presentation import into ReChorder is unsupported. Text ChordPro files
also use `.pro` and still follow the chart importer.
[Compatibility checks and limits](COMPATIBILITY.md)

## Saved arrangements and files

Use **Saved arrangements** in the song editor to reopen or delete a ReChorder
arrangement. Deleting it removes it from the active list while preserving
previously exported files and history. Generating another arrangement saves
a new presentation alongside the previous one.

The browser's download prompt supplies destination selection; enable “Ask where to save each file” if desired. `ReChorder open-exports` opens the staging directory. The CLI's `--output-directory` creates another copy without overwriting and honors directory exclusions from older settings. No API endpoint opens arbitrary files or claims that OS file opening performed a verified import.
