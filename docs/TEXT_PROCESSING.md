# Document processing and review

The shipping pipeline runs locally using deterministic rules, with an optional
installed-local-model contract. See [offline extraction](EXTRACTION_MODES.md).

**MVP integration (2026-11-13):** the SongSelect layout branch now accepts 47 of 51
supplied charts, with exact normalized lyric text/order on five reviewed charts.
Those five influenced development; acceptance and regression tests are not an
independent accuracy estimate. General layouts remain less reliable. See the
current benchmark report (private workspace, `ReChorder-lab/PIPELINE_REPORT.md`).

## Evidence → source-specific layout → classification → review → song → slides

File adapters build a `SourceDocument` while preserving original bytes. PDFs retain pages, blocks, lines, bounding boxes, font spans, page dimensions, and span start columns. Text inputs record encoding and detector uncertainty. Genuine URL escapes in filenames are decoded before sanitization; arbitrary `_20` strings are never replaced in lyric text.

PDF spans also retain baselines. The source probe selects SongSelect-specific or
generic layout reconstruction before semantic parsing. `LayoutAnalysis` retains
the unmodified extracted rows, reconstructed-to-original span ranges, route and
version; active document rows carry region IDs. The Song schema remains the strict
editing/generation contract. Older documents load without layout fields. This
intermediate stage selects one reconstruction; it is not a graph of competing
interpretations, and inserted spacing has no original glyph mapping.

SongSelect rules separate chord and lyric baselines, identify supported columns,
exclude music typography/directions and footer regions, and prevent isolated C/B/A
chords becoming section headings. Generic reconstruction uses its own route.
Unsupported SongSelect layouts produce an explicit fallback warning. Sparse
selectable text with many vector paths warns that OCR may be necessary; neither
OCR nor any trained model is bundled.

The analyzer classifies source fragments as lyrics, headings, chords, directions, title, authors, musical metadata, copyright/licensing, page furniture, blanks, or unknown content. Each decision records its evidence, reasons, rule score, and review state. These scores are heuristics, not calibrated probabilities. Repeated PDF headers/footers stay in evidence even when omitted from the cleaned extraction preview. Headings support lettered variants, turnarounds, solos, and headings glued to key-change metadata.

Chords are separated before whitespace is collapsed within lyric lines. Canonical characters map back to source columns. An adjacent chord row can annotate a lyric line on the same page, with approximate anchors based on span geometry. Unmatched chord rows, bar grids, repeat notation, and instrumental passages are retained as musical blocks. Letters separated by spaced hyphens join in the proposed lyric text, as in `qui - et` becoming `quiet`. Word-internal hyphens and long punctuation dashes remain. In text documents, multiple blank lines express one stanza boundary. PDF vertical gaps remain layout evidence unless **Use PDF vertical gaps as stanza breaks** is selected during review. Explicit lyric lines and sections remain editable. Optional PDF wrap joins and ambiguous one-sided syllable joins are reviewable.

SongSelect directions such as `(To Chorus 2)` can identify a unique printed
target in Extraction decisions. Compound, numbered-pass and alternate-ending
cues remain available for manual review of the arrangement. The corrected
boundary audit (private workspace, `ReChorder-lab/SONGSELECT_BOUNDARIES.md`) lists the affected
charts and scores them separately.

At generation time, display text collapses stray horizontal whitespace.
**Remove parentheticals** omits balanced parenthetical text. **Expand musical
contractions** expands forms like `ev'ry` and `heav'n`. Common modern forms
such as `I'll` and `we’re` stay as written. **Remove punctuation** preserves
apostrophes. These options apply to the generated lyrics.

**Sentence** capitalizes the first letter of each source lyric line and recognizes
whole names and titles such as God, Jesus, Holy Spirit, Christ, Lord, Messiah,
Savior, Saviour, King of Kings and Prince of Peace. The list is in
`core/text_rules.py`. It leaves ambiguous pronouns lowercase within the line.
**As written** preserves deliberate styling. Display changes leave the saved song intact.

The slide preview updates as arrangement and generation settings change. It
uses the same generator as export and is based on the saved song revision.
Drag a section from the lower row into the upper arrangement or click it to append a visit. Drag a visit to reorder it or click for move and remove controls. The section picker collapses
identical labeled lyric sections while preserving existing arrangement visits.
Distinct lyric variants stay available.

If a chart marks multiple numbered endings and each has a distinct, resolved
`(To …)` destination, slide generation selects the ending for the immediate
next section. An info icon on the affected visit shows the selected chart or
custom ending on hover or keyboard focus. Click or tap the visit to change
**Last line before …**. The override applies to every occurrence of the same
section transition. Clear the field to restore the chart ending. **Save Lyric Slides** records the order,
ending choices and formatting. Export reads the saved slides.

### Similar imports

Import suggestions rank identical source bytes first, then a matching CCLI
number, then a normalized title or alternate title. A matching writer credit
strengthens a title match. Lyric overlap can also surface candidates with at
least six shared three-word sequences and a similarity of at least 65%.
The dialog shows the reasons and the saved writers.

**Create new arrangement** maps reviewed sections to saved sections with
matching lyric text and role. If the mapping is incomplete, the editor asks
you to build an order from the saved sections. **Override existing song** opens
the import for review and creates a new revision when saved. It checks that
the selected saved revision is still current.

Suspected mojibake produces a strict encoding-repair suggestion. Replacement characters are flagged as potentially unrecoverable. Positioned SongSelect imports use a second pass to reclassify chord grids and matching running headers, restore probable sung lines below chords, and recover ligatures using verified drawings in the embedded PDF font. Recovered characters point to the original glyph slot, and unrecognized glyphs stay flagged. Review lists the changes and still flags split lyric baselines and alternate endings or chord versions. Individual syllable-repair suggestions preserve inline chords. User wording corrections and joined lines keep source IDs but clear precise character maps when those maps would be misleading.

PDF page labels at the page edge are excluded when they match the physical page number. A parenthesized chord group can be recognized inside a chord-only PDF row. Positioned SongSelect imports can join same-font fragments on the same baseline within a single section and column. Column evidence from side-by-side headings, music blocks, and manual text or category overrides can preserve a break. Review shows which fragments were joined and flags uncertain splits.

## Review workflow

Open **Extraction decisions** during import or song editing. The collapsed header shows how many lines need review. Filter to uncertain decisions, changed lyrics, excluded metadata, or all source lines. Rows show original/proposed text (labelled reconstructed rows for layout PDFs), page/paragraph, category, reasons, and changes. Change categories to restore excluded content, correct wording, accept suggestions, and mark decisions reviewed. SongSelect rules support the same correction controls as generic rules; they are not treated as model output. Parser identity and warnings survive review.

Choose **Preview processing changes**, inspect the diff, then **Apply candidate to editor**. Applying updates the unsaved editor. The regular Save button commits a revision. Split/join lyric lines in the section textareas. Musical-passage controls edit chord grids, directions, annotations, placement, and content type without JSON.

For a saved song, **Reprocess original for review** proposes a new parse of the immutable original, including a comparison with unsaved editor changes. It never writes a revision or export. Matching previously accepted source-line overrides are retained; mismatched IDs/text are flagged instead of silently applied to unrelated lines. Manual section corrections remain visible in the diff and saved in the old revision until explicit application and saving. If the editor changes after previewing, refresh the candidate before applying it.

Mapped CSV imports reuse retained mapped document evidence. Legacy imports without retained mappings use their original extracted text. Older songs without reports can be reprocessed; all prior revision JSON remains untouched.

## Canonical model and generation

The pilot displays up to two lyric lines per slide on solid Midnight.
The default is 36 pt Arial. Settings can set a different family, 12–80 pt size
and capitalization for new arrangements. Presentation controls override these
per deck. Within a section the editor shows consecutive lyric lines. Empty rows
and lines emptied by display cleanup consume no slide slots. Source stanza
indices remain available in structured song data. New pilot arrangements ignore
stanza gaps. Manual breaks retained in older arrangements or supplied by the API refer to zero-based line indices,
including when adjacent text disappears during display cleanup.

The generator uses Pillow to measure glyph advances from known local font
files and reserves 4% of the text width. If a file is unavailable, the UI flags
estimated widths. The app uses built-in PDF font metrics in that case.
Titles, credits and cue slides can shrink independently to fit. Long phrases wrap at spaces, using punctuation and short English
function words as break cues. A second pass balances slides and can join adjacent
short phrases on one display line to avoid a stranded line. Each section visit
starts a fresh slide. An oversized unbroken word is identified for correction.
Saved presentations retain their slides and typography when local defaults change.
Reference evaluation (private workspace, `ReChorder-lab/SLIDE_LAYOUT.md`)

Section role (`verse`, `intro`, `turnaround`, etc.) and content type (`lyrical`, `instrumental`, `mixed`, `unknown`) are independent. `Section.lines` remains the authoritative lyric list. `Section.musical_blocks` holds typed chord grids/directions/annotations placed before zero-based lyric indices. An intro containing words is lyrical; an otherwise verse-labelled chord-only section is instrumental.

- **Include non-lyrical sections** defaults to off. Musical sections/blocks remain in storage and arrangement but produce no slides.
- When enabled, musical passages produce labelled cue slides. Grids appear when **Include chords** is also enabled; directions can appear without chords. Mixed sections retain lyrical content regardless.
- Metadata, legal footers, and page furniture are not lyric slides. Copyright-slide generation remains separate.

```bash
ReChorder songs reprocess <song-id>  # unsaved candidate/diff
ReChorder generate <song-id> --include-non-lyrical --include-chords
```

`POST /api/import/review` accepts a song snapshot, options, and line overrides. `POST /api/songs/{id}/reprocess` accepts an optional current editor snapshot. Both return unsaved candidates; normal edit/save endpoints enforce revision conflicts.

## Compatibility, assistance, and tests

New fields live inside existing canonical JSON. Old songs and generated presentations load with conservative defaults. Existing revision rows are never rewritten; no SQLite table change is needed. New saves record the selected parser version, evidence, and review choices.

`core/assistance.py` provides an optional local classifier contract restricted to classifications of existing source IDs. Validation rejects invented or duplicate IDs. No model/runtime is bundled or configured in production. N-gram, spatial, BiLSTM,
small language model and OCR experiments now live in `../../ReChorder-lab/`.
The November 22 comparison (private workspace, `ReChorder-lab/old-reports/BACKEND_OCR_REPORT.md`) supports
further generic/OCR line-filter research, but not automatic spelling correction
or promotion without independent validation.
Any future integration must preserve source evidence and require review.

Regression tests cover metadata leakage, footer contamination, lettered headings, Unicode/spacing maps, chord preservation, musical passages, syllable/encoding suggestions, PDF geometry/stanzas/wraps, repeated sections, candidate-only reprocessing, unsaved edits, matching review decisions, and old JSON. The real-browser test accepts a repair, previews/applies it, generates with independent musical/chord controls, and discards a reprocessing candidate.
