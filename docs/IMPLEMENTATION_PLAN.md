# Development priorities — 2026-11-22

Current implementation and unresolved choices live in
PROJECT_STATUS (private workspace, `PROJECT_STATUS.md`). Historical research recommendations
are dated evidence, not instructions to undo the integrated deterministic MVP.

1. Review chart reconstruction differences following the PDF reader migration (private workspace, `ReChorder-lab/PDF_READER_MIGRATION.md`).
2. Obtain independent references for outlined-body SongSelect charts and untouched
   matched chord/lyric exports. Keep all versions of a song in the same split.
3. Evaluate selective OCR and the promising generic rules-plus-BiLSTM line filter.
   Do not substitute a spelling corrector for reliable recognition. Audit model
   and transitive binary licenses; the tested OpenCV wheel contains LGPL FFmpeg.
4. Define optional extractor registration, capabilities, installation status,
   versioned worker packages, progress/cancellation and evidence candidates before
   final Song construction. Preserve unknown roles and coverage uncertainties.
5. Simplify frontend workflow/state boundaries without changing revision safety,
   review controls, source preservation or the backend API unnecessarily.
6. Scope video uploads and permitted online acquisition as v2 heads. Keep local
   offline operation independent of network services. YouTube acquisition remains
   an unresolved provider-policy/product decision, not implemented download support.
7. Validate the actual packaged artifact on each supported OS/architecture.
8. For v1, design a graphical reflow editor. Let operators drag phrases and
   lines between adjacent slides, split and join slides and preview the result.
   Keep these edits separate from section order and the source lyrics.

No ML/OCR promotion, frontend rewrite or optional-head manager was implemented by
the November 22 research pass. The MVP exports TXT, PPTX, PDF and experimental native `.pro` files. Direct ProPresenter delivery is planned for v1 and needs real-installation testing. See [Packaging](PACKAGING.md).
