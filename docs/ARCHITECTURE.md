# Architecture and data model

`backend/rechorder/core` contains Pydantic v2 domain objects and deterministic transformations. `sources` extracts documents and describes optional discovery adapters. `exporters` implements adapters for generated presentations and a separate ChordPro serializer for saved songs. `storage` owns SQLAlchemy rows, repositories, and Alembic migrations. `services.py` is the shared application boundary for FastAPI and Typer. `frontend/src` supplies the local React interface; its production build lives under the backend static directory.

## Domain

- **SourceDocument / LayoutAnalysis**: raw extraction plus an optional source-specific
  reconstruction with baseline/region evidence and links to original span ranges.
  Parsing and review operate on derived rows without discarding raw evidence.
  `ProcessingReport` records the route's decisions, overrides and warnings before
  canonical song content is generated. Layout fields are additive JSON fields;
  existing revisions require no database migration.
- **Song**: stable UUID, revision UUID/number, content hash, title/aliases, CCLI number, authors/publishers/copyright/licensing, original text, original blob hash, source provenance, musical metadata, canonical sections, and default arrangement.
- **Section**: stable textual ID, musical role, content type, display label, ordered lyric lines, and musical blocks anchored before lyric indices. A line contains text, stanza index, source IDs/column mappings, and separate `(symbol, column)` chord annotations. Chord columns refer to canonical lyric positions after cleanup; PDF placement uses retained font-span geometry and remains approximate. See [Document processing](TEXT_PROCESSING.md).
- **Arrangement**: ordered references to section IDs. Repeating `chorus1` does not duplicate canonical lyrics. The generic document parser merges identical explicit sections of the same kind. The native ChordPro reader keeps explicitly written sections separate and resolves a chorus recall to the preceding chorus. Different lyrics under a repeated heading receive unique IDs for review.
- **GenerationConfig**: line/stanza splitting, orphan avoidance, title/copyright/labels, case/punctuation/chords, local style, and manual break indices.
- **Presentation**: song/revision references, arrangement/config, title, hash, and slides. A slide has a UUID5 logical ID derived from song/revision/section/occurrence/position/kind, lyric lines, theme, optional beat offset and notes. These reserved fields permit future synchronization without coupling generation to playback.

Three distinct layers remain visible: original source, editable canonical song content, and presentation-only transformations. Save original bytes in `source_blobs`; never write corrections back to them. The edit service rejects changes to original text/blob/provenance. Restoring historical content creates a new revision.

## SQLite

| Table | Purpose |
| --- | --- |
| `songs` | Stable identity, current title/CCLI/metadata, timestamps |
| `song_revisions` | Immutable canonical JSON, hash, provenance, monotonic revision number |
| `presentations` | Exact revision, arrangement, generation configuration, generated JSON/hash |
| `imports` | Saved import/reuse history |
| `exports` | Presentation, file format, staged path/hash/time. Older rows retain their historical target. |
| `source_blobs` | Deduplicated original document bytes by SHA-256 |
| `external_links` | Legacy reserved table retained when upgrading existing libraries |

Foreign keys, a unique song/number constraint, SQLite write transactions, and immutable revision triggers protect related data. CCLI identity and normalized title/authors provide duplicate candidates. Exact canonical content hashes reuse unchanged revisions. Changed incoming content matching a song requires editor review rather than automatic replacement. Different CCLI IDs are kept separate when only title/authors match. Names alone never authorize external replacement.

Optimistic editor checks compare the expected revision under a per-process lock and transaction. This MVP is a single-process desktop service; do not run multiple API workers or several instances against one data directory. A conflicting CCLI update rolls back the transaction. Revisions cannot be updated or deleted even through raw SQL without explicitly removing triggers.

The selected parser constructs an editable `Song` during import preview. It uses format-specific evidence to establish lyric lines and section boundaries before projection. Saving persists the reviewed `Song` as a revision. Slide wrapping and grouping operate on that shared model and presentation settings.

Previewing retains original document bytes, including abandoned previews, in backups. The song and import-history records are created on save.

## Migration and backup

`storage/database.py` supplies a connection to Alembic and upgrades to `head`. `0001` is an explicit schema migration, independent of the ORM's current `Base.metadata`; tables are not recreated on startup. Future changes require a new migration. Back up before upgrading. The downgrade in development intentionally removes tables and must never be run against valued application data.

The backup service uses SQLite's backup API to include committed WAL pages, then packages that database, settings, and staged export files into a ZIP. Original uploads are inside SQLite. Keep the app stopped during restore; backup export paths are absolute and must be updated if relocating. Backups contain user lyrics and local paths and should be stored with appropriate user filesystem permissions.

## Local boundary

The CLI binds Uvicorn to `127.0.0.1`. Trusted Host checks and Origin checks protect browser mutations. Presentation exports write to an application staging directory. ChordPro downloads stream a saved song revision directly. Browser download actions let users choose a destination using browser settings. Local CLI users can name explicit input and staging paths; directories protected by an earlier installation remain excluded from exports.

Uploads are restricted to supported formats and 20 MB, extracted text to two million characters, expanded DOCX to 100 MB, and PDFs to 500 pages. Macros and embedded code are never executed. The service is a local single-user application; do not expose it on a network or publish it behind a proxy.

## Library organization

The ribbon loads `GET /api/library-layout`. Folder names, assignments by
song UUID and the re-import tip preference live in the library's settings file.
`PUT /api/library-layout` checks the layout version under the application lock.
A stale update returns 409 and the UI refreshes its copy. The normal settings
endpoint preserves this separate section. Backups include it. Moving a card
does not change song metadata, revision history or presentation content.
