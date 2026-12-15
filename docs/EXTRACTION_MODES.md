# Offline extraction

Launch the local app with `ReChorder serve --open-browser`.
`RECHORDER_DATA_DIR` selects the local library; the default is `~/.rechorder`.

## What production currently does

1. A file adapter reads native ChordPro or extracts TXT, mapped CSV, RTF, DOCX or selectable PDF text into
   `SourceDocument`, retaining original bytes and available geometry.
2. Saved-conversion matching offers existing songs, presentations and downloads.
   The popup permits reuse, cancellation or processing the new document. Identity
   hints and text overlap are suggestions, not proof that arrangements are equal.
3. The ChordPro head parses chart directives and inline chord offsets directly from source lines. The SongSelect adapter identifies the source before reconstructing PDF layout.
   It groups spans by baseline, separates supported columns and applies source-specific
   music/typography/footer rules. Original extracted lines and span-range links remain
   attached as `LayoutAnalysis` evidence.
   Its second pass separates leaked chord grids and running page titles, checks that
   likely sung lines align below their chords, and restores verified ligatures from
   known glyph drawings in the embedded font. Corrections remain visible in review.
4. An explicitly injected `LocalLyricModel` may process other documents; otherwise
   generic PDF layout reconstruction and deterministic rules produce a reviewable song.
   For PDF rows that could be either a chord or a section abbreviation, the classifier
   compares the left edge with explicit headings in the same page and column. A gap
   greater than one font height or a distinct local chord typeface/size can favor a
   chord. When heading margins are unavailable, nearby chord rows supply context.
   Labels such as Verse 2B and Chorus are recognized directly.
5. The editor saves only after review. Reprocessing proposes an unsaved candidate.

The November 13 layout update matches normalized lyrics and order on all five
reviewed SongSelect charts and accepts 47 of 51 SongSelect documents in the supplied
collection. Acceptance does not establish accuracy on unreviewed documents. Three
outlined-body charts need OCR; another layout is unsupported. Pages with little
selectable text and many vector drawings receive a coverage warning. A populated
preview is not proof of complete extraction. See the
pipeline report (private workspace, `ReChorder-lab/PIPELINE_REPORT.md`) for evaluation limits.

The public local-model contract remains in `core/extraction.py`. There are no
trained weights or automatic downloads in the application. The existing rules,
manual correction tools and saved-conversion reuse remain available.

## Research status — 2026-11-22

The backend/OCR benchmark (private workspace, `ReChorder-lab/old-reports/BACKEND_OCR_REPORT.md`) finds a useful
generic rules-plus-BiLSTM line-filter candidate, but no production-ready automatic
text corrector. Both production PDF routes now consume positioned pdfplumber glyph runs.
See the reader migration results (private workspace, `ReChorder-lab/PDF_READER_MIGRATION.md`). Raster-only OCR was scored on annotated documents,
not on the three outlined-body originals lacking references. These distinctions
supersede any reading of the old reports as a claim that ML/OCR already ships.

The regional OCR and chord-placement benchmark (private workspace, `ReChorder-lab/CHART_RECOVERY_REPORT.md`) tests recovery from missing or corrupt text layers. Both PDF experiments remain lab-only.

Optional installable heads, video OCR and online acquisition remain proposals.
Keep source acquisition separate from extraction and make network use explicit.
See project status (private workspace, `PROJECT_STATUS.md`) for pending user decisions.

## Further branching work

Source-specific and generic selectable-PDF layout routes now exist. A complete
page/region probe, additional structured song adapters, compact classifiers and local OCR
remain future work. Container type alone is insufficient; pages can mix selectable
text, outlined glyphs and images. The diagram describes that broader target:

```mermaid
flowchart TD
    A[Input bytes] --> B[Saved source match and manual reuse choice]
    B --> C[Container and page probe]
    C --> D{Source and layout evidence}
    D --> N[Native ChordPro with directives and chord offsets]
    N --> K
    D --> E[Recognized SongSelect chart or lyric layout]
    D --> F[Unknown selectable layout]
    D --> G[Outlined or scanned lyric regions]
    E --> H[Format-specific geometry and chord separation]
    F --> I[Geometry plus compact line classifier]
    G --> J[Local OCR then line classification]
    H --> K[Source-backed document IR]
    I --> K
    J --> K
    K --> L[Coverage, reading order and section checks]
    L --> M[Manual review then canonical song]
```

Keep original character/span IDs, coordinates, line/region roles and uncertainty in
that IR. Classification should select source material, not generate replacement
lyrics. Preserve repeated sections and chord offsets separately from lyric text.
Ambiguous formats and low-coverage pages need an explicit review/OCR decision.

Both PDF routes look for a continuous vertical gap between text blocks before
joining spans on the same baseline. At least three distinct baselines on each
side and overlapping vertical ranges support a two-column reading. The reader
orders the left column before the right and can place a spanning title or credit
outside the column body. Pages with insufficient gutter evidence use the existing
left-margin grouping.

The layout stage preserves original extraction under
`document.layout.source_lines` and span mappings under `document.layout.links`.
The active `document.lines` remain editable reconstruction candidates. This stage
currently selects one grouping/order; competing interpretations and unresolved
section candidates are future extensions. Keep the final song schema strict while
allowing earlier stages to preserve uncertainty. Real SongSelect lyric-only exports
are still missing from the held-out corpus. See the historical
benchmark report (private workspace, `ReChorder-lab/old-reports/2026-11-12-OFFLINE_REPORT.md`) and the current pipeline report.

## Word and direct lyric sheets

Upload DOCX through Import. Word paragraphs, manual line breaks and table cells
supply ordered text evidence. Explicit verse/chorus headings and a separated
title/credits header activate direct lyric grouping for supported Word and plain
text layouts. Review inferred header roles in Extraction decisions. Blank lines
preserve stanzas, as do paragraph boundaries following multiline Word paragraphs.
Chord-bearing inputs use the existing chord and lyric classification rules.

Apple Pages users can choose **File → Export To → Word** and import the resulting
DOCX through this same workflow. Native Pages documents require conversion.
[Apple’s export instructions](https://support.apple.com/guide/pages/export-to-word-pdf-or-another-file-format-tance1161f26/mac)
