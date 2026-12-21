# Level 04 Evidence — Forecasting and Corporate Valuation

**Status:** REVIEW (awaiting owner acceptance)  
**Date:** 21 December 2026 (Asia/Damascus, UTC+3)  
**App:** VANGUARD OS 0.4.0 · Schema v4 · Registry 1.1.0  
**Repo:** `/workspace/vanguard-os` (local only; **no remote; nothing pushed**)

## Owner approvals recorded this step

| Item | When (Asia/Damascus) | Message |
|---|---|---|
| Level 03 ACCEPTED | 21 Dec 2026, 16:43 | "Proceed" |
| Level 04 plan + all recommended defaults APPROVED | 21 Dec 2026, 16:43 | "Proceed" (Part B) |

Level 03 acceptance was recorded in `CURRENT_STATE.md` and `docs/ACCEPTANCE_MATRIX.csv` (P03-01..P03-04 → ACCEPTED) the same way Level 02 was recorded in commit `6431d59`. Plan copied to `plans/level-04.md`.

## What was built

- **Schema v4** additive migration `0004_forecast_valuation.sql`: scenario, scenario_revision, assumption, financing_event, forecast_run, valuation_input, valuation_run, model_snapshot. Tested snapshot rollback (v3 ← .pre-migrate).
- **Forecast engine** (pure Decimal): named scenarios with immutable revisions; assumption provenance; annual 3-statement forecast (default 5 years from DEMO FY2025); balance check every year; unreconciled history cannot be Ready; negative cash → Qualified shortfall, never auto-financed; tax 0 when EBT ≤ 0; explicit financing events only.
- **Valuation engine**: FCFF, Gordon TV (Blocked when WACC ≤ g), optional exit-multiple TV shown separately, DCF EV, EV→equity bridge with double-count block, manual dated shares/price (missing N/A; >90 days Qualified; no Buy/Hold/Sell), manual peer multiples with inclusion reason, 5×5 sensitivity heatmap with N/A hatched cells, stale marking on revision, immutable model snapshots + A4 PDF.
- **UI:** Forecast sub-tab inside Financials; Valuation tab live (corporate DCF). Private Bank look retained. Academy Learn cards for CORP.FCFF / DCF_TERMINAL / DCF_EV / EquityBridge.
- **Hand-calc 2026 fixture:** closing cash **107.619048**, FCFF **24.047619** (covered in unit + integration tests).
- **Golden G008–G012** covered in unit tests.
- **No new dependencies.** Offline runtime, Decimal-only money, missing ≠ zero, provenance on results.

## Acceptance IDs P04-01..P04-04

| ID | Coverage | Result on box |
|---|---|---|
| P04-01 | Scenario + balanced 3-statement forecast; hand-calc; negative cash / unreconciled gates | PASS (unit + integration) |
| P04-02 | FCFF/DCF/Gordon/bridge/heatmap; WACC owner-entered; G008–G012 | PASS (unit + integration) |
| P04-03 | Forecast UI under Financials; Valuation tab live; Learn cards; no recommendation labels | PASS (e2e) |
| P04-04 | Schema v4 additive + rollback; immutable snapshot PDF in reports/ | PASS (integration + sample PDF) |

## Commands and results

```
QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q
→ 74 passed (exit 0)

.venv/bin/ruff check src tests → exit 0
.venv/bin/ruff format --check src tests → exit 0 (80 files)
.venv/bin/mypy src → exit 0 (59 source files)

bash packaging/install.sh --prefix /tmp/vanguard-l04-prefix
→ installed 0.4.0 PySide6 6.12.1 openpyxl 3.1.5; desktop-file-validate: OK

unshare -rn …/vanguard-os diagnose → schema 4, FK 1, integrity ok (exit 0)
unshare -rn env QT_QPA_PLATFORM=offscreen timeout 4 …/vanguard-os → exit 0
unshare -rn env DISPLAY=:1 QT_QPA_PLATFORM=xcb timeout 4 …/vanguard-os → exit 0
```

## Screenshots (real captures, inspected)

Directory: `evidence/level-04/screenshots/`

1. `01_forecast_light.png` — Financials → Forecast, Base scenario Ready, assumptions + FY2026..2030 grid (light)
2. `02_valuation_dcf_light.png` — Valuation DCF & Bridge, EV/VPS, Learn buttons (light)
3. `03_valuation_sensitivity_light.png` — WACC×g heatmap with N/A hatched cells (light)
4. `04_valuation_dark.png` — Valuation sensitivity in dark theme
5. `05_forecast_dark.png` — Forecast in dark theme
6. `06_valuation_narrow_1024.png` — Valuation at 1024×720 (buttons wrap to a second row; card labels wrap and are fully readable)
7. `07_forecast_narrow_1024.png` — Financials → Forecast at 1024×720 (tables stacked; assumptions table with full columns)
8. `08_forecast_narrow_1024_scrolled.png` — same view scrolled down to the annual forecast grid (all five years readable)

**Visual notes / fixes applied:** Valuation title was clipping behind action buttons → header split into title row + actions row; re-captured. Dark heatmap N/A cells gold-hatched and labelled. Narrow window usable; no gradients/shadows.

## Review fixes (21 December 2026, after internal review; status stays REVIEW)

1. **BLOCKER — snapshot PDF unreadable (text squashed into a thin strip under the brass rule).** Cause: `src/vanguard/infrastructure/valuation_pdf.py` created a `QPdfWriter` without `setResolution(150)`. Qt's default is 1200 dpi, while the painter layout and the Level 03 `pdf_report.py` assume 150 dpi, so positions and font sizes were drawn at mismatched scales. Fix: added `writer.setResolution(150)` (plus anti-aliasing hints, as in Level 03) and gave wrapped valuation-page lines enough height. Sample PDF and `pdfcheck/` renders regenerated; every page was inspected **visually** (not only by text extraction) and is readable. Cover now reads "Scenario: Base" (no duplicate "(Base)").
   Regression test: `tests/integration/test_level04_snapshot_pdf_layout.py` — (a) `pdftotext -bbox` must show text reaching well below the top band on each page; (b) a rendered page must have dark ink below 100 pt. Both fail when `setResolution(150)` is removed and pass with the fix.
   Level 03 dossier `evidence/level-03/DEMO-CORP_sample_dossier.pdf` re-rendered and inspected: all 3 pages correct.
2. **Narrow 1024×720 Valuation:** action buttons now use a wrapping flow layout (second row instead of clipping); summary card labels wrap ("Terminal g", "Enterprise value", "Value / share", "Price ref (Ready)" all fully readable).
3. **Heatmap:** row labels use one consistent colour; negative value-per-share cells (-2.03, -0.31) are red; in dark mode the heatmap now uses the dark surface with readable contrast.
4. **Forecast assumptions:** displayed rounded (rates up to 6 decimals, days 2 decimals, e.g. 0.133333, 133.83); stored/computed Decimal keeps full precision, shown in the cell tooltip.
5. **Forecast heading:** "Scenario: Base · rev 1 · base FY2025 · 5y · XTS" (duplicate "(Base)" removed).
6. **Forecast tables:** at 1440×900 the side-by-side tables clipped Basis / Source / FY2030 columns; the tables now stack (assumptions above forecast) whenever the panel is narrower than 1000 px, so every column is readable, with vertical scrolling. On Forecast, the historical Basis/Display selectors and KPI cards are hidden to free height. Source text that is elided at 1024 is available in full as a tooltip.
7. `scripts/capture_level04_screenshots.py` cleaned (ruff) and extended with the narrow Forecast capture.

Checks after review fixes:

```
QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q → 78 passed
.venv/bin/ruff check . → All checks passed
.venv/bin/ruff format --check . → 142 files already formatted
.venv/bin/mypy src → Success: no issues found in 59 source files
git remote -v → (empty)
```

## Sample snapshot PDF

- Path: `evidence/level-04/reports/DEMO-CORP_valuation_snapshot.pdf`
- Pages: **4** (cover, forecast, DCF/bridge, sensitivity)
- Verified via `QPdfDocument` + `pdftotext` (cash 107.62, FCFF 24.05, WACC 0.10, EV 479.43, VPS 24.94, disclaimer present)
- Page PNG renders: `evidence/level-04/pdfcheck/page_01.png` … `page_04.png`

## Not run

- Omarchy / Arch Wayland laptop check
- Real 4 GB RAM limit measurement
- Interactive human visual sign-off on owner laptop
- Startup RSS / peak memory profiling (not measured this run)

## Out of scope (unchanged)

Banking, credit, market data / peer screens, full Research workspace, any recommendation output, new dependencies, remotes/push.

## Deviations / known limitations

1. DEMO-CORP seed maps GP and EBIT but not COGS/opex lines; forecast base year **derives** COGS = Rev−GP and opex = GP−EBIT when missing (documented in application layer). Depreciation line not in statement rows; demo uses 40 for FY2025 when absent.
2. Heatmap default spans widened to ±3pp WACC / ±2pp g so invalid WACC≤g cells appear in the 5×5 grid.
3. Comparables are manual dated inputs only (no market screen) — as planned.
4. Laptop/Wayland/4 GB checks: **Not run**.
