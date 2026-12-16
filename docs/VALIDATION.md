# Validation record

## 2026-12-15

The PDF update passed 124 backend tests, Ruff, mypy, frontend type and
format checks, the production build and Chrome downloads. The rebuilt
macOS arm64 executable exported TXT, PPTX, PDF and PRO and reopened the
temporary library after restart.

On macOS, WorshipTools Presenter 2026.1.14-beta.2 logged Keynote launch
error `-600` for both failed PPTX imports. An eight-slide test reproduced
the error. With Keynote running, the same conversion steps rendered all
13 and 30 slides from copies of the two original decks. New PPTX files use
exact 960 × 540 point dimensions to avoid a one-pixel rounding loss.

PDFium rendered all 58 pages across two saved arrangements and a 15-page
test deck. Isolated copies of Presenter's PDF conversion workflow rendered
all 58 pages as nonblank 2666 × 1500 JPEGs. These tests stopped before library
import or synchronization. [Mac troubleshooting](TROUBLESHOOTING.md#worshiptools-presenter-on-mac)

The colors, sentence case and native export update passed 120 backend tests,
Ruff, mypy, frontend type checks, formatting and production build. Chrome
verified color changes, clear backgrounds, saved settings and all three
downloads. The macOS arm64 frozen executable exported all three formats in
an isolated library and restarted successfully. See the [native format
checks](COMPATIBILITY.md) for the limits of the cross-version test.

## 2026-11-13

Executed on macOS arm64, Python 3.13, with installed Chrome. Results recorded on that date:

| Check | Result |
| --- | --- |
| External backend regression suite | 81 passed |
| Backend/test Ruff and formatting | Passed |
| Backend mypy | Passed, 37 source files |
| Frontend typecheck, formatting and production build | Passed |
| Relocated Chrome browser smoke test | Passed |
| PyInstaller 6.22.3 macOS arm64 one-folder build | Passed; approximately 111 MB uncompressed |
| Frozen executable smoke test and restart | Passed |

Tests, original fixtures and browser artifacts now live in `../../ReChorder-tests/`.
The browser uses an isolated temporary database. It verifies import, review,
correction, immutable revisions, arranging, slide previews, TXT/PPTX downloads,
reload/reopen and mobile overflow. Runtime tests also forbid external HTTP during
local import/reprocess/export and verify removal of retired routes and startup
switches. Old settings and historical engine metadata remain readable. The browser
test now imports an original synthetic SongSelect PDF, changes a reconstructed
lyric row, previews/applies the correction, retains the SongSelect parser label and
saves. Backend tests cover preserved raw geometry and corrections through reprocess.

The frozen test launches the actual macOS binary from an unrelated working directory
using a temporary library and an OS-assigned loopback port. It verifies bundled UI
assets, database migrations, SongSelect PDF layout, DOCX/RTF import, save/reprocess,
TXT/PPTX exports and reopening after restart. The build includes the UI, migrations,
Office templates and installed dependency metadata/licenses; no lab/test data or
ML runtime is bundled. Optional SQLAlchemy-driver warnings (`pysqlite2`, `MySQLdb`)
do not affect the tested SQLite backend. This is an ad-hoc-signed local build,
not a notarized macOS release. Windows, Intel Mac, Linux and clean-machine launch
remain untested; see [Packaging](PACKAGING.md).

Passing functional tests does **not** establish extraction accuracy. The integrated
layout branch matches normalized lyric text/order on five reviewed SongSelect
charts; those examples influenced development. Acceptance on 47/51 supplied charts
is not an accuracy score. General layouts, section labels and chord anchors need
further independent evaluation. See the current pipeline report (private workspace, `ReChorder-lab/PIPELINE_REPORT.md`)
and historical model benchmarks (private workspace, `ReChorder-lab/old-reports/2026-11-12-OFFLINE_REPORT.md`). Standard regression
fixtures contain original test lyrics; research inputs and downloaded weights
remain outside the application.

PyMuPDF SWIG and Starlette TestClient deprecation warnings remain upstream warnings.
This automated run excluded ProPresenter, SongSelect retrieval and library mutation.
A pilot tester later confirmed a successful manual `.pro` import into ProPresenter.

## November 22 PDF backend research pass

Application code, dependencies and packaged binaries were unchanged. New reader,
OCR and character-correction experiments are validated separately; their checks
do not imply a fresh run of the application checks above. See the
research report (private workspace, `ReChorder-lab/old-reports/BACKEND_OCR_REPORT.md`).

## November 22 ChordPro integration

The backend suite passed 88 tests. The browser smoke uploaded a native ChordPro file, saved it and downloaded the expanded arrangement from the editor. API tests also verified immutable source bytes, exact revision selection, review-only reprocessing and validation failures. Backend lint and type checks and frontend formatting, type checks and build passed. The frozen pilot predates ChordPro. Testing a rebuilt package and opening the chart in a third-party editor remain release checks. Chart recovery benchmark (private workspace, `ReChorder-lab/CHART_RECOVERY_REPORT.md`)

## December 6 PDF reader migration

All 94 backend tests passed, including crop and page rotations of 0°, 90°, 180°
and 270°, and password-protected import diagnostics. Ruff and mypy passed. A
fresh macOS PyInstaller folder bundle using the existing frontend assets passed
the frozen smoke test, including SongSelect PDF import, saving, export and
restart. This verification build used a temporary output directory. See the
reader comparison (private workspace, `ReChorder-lab/PDF_READER_MIGRATION.md`) for corpus results.

## December 14 MVP cleanup

The backend suite passed 101 tests, including an upgrade with an existing export
and local import, reprocessing and export with network connections blocked.
Ruff, mypy, frontend type and formatting checks, the production build, and the
desktop/mobile browser smoke passed. The rebuilt macOS arm64 executable passed
PDF, DOCX and RTF import, TXT/PPTX export, and restart against a temporary
library. Its embedded module archive was checked for the removed destination
client and HTTP client packages. Other operating systems still need pilot builds.
