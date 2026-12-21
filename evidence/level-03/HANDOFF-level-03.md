# Level 03 Handoff — Historical Financials, Contextual Academy MVP & First Research Dossier

- **Status:** `REVIEW` (implemented and verified on build box; **NOT accepted** — awaiting owner review)
- **Date:** 21 Dec 2026 (Asia/Damascus, UTC+3)
- **Plan:** `plans/level-03.md`
- **Evidence:** `evidence/level-03/EVIDENCE.md`

## What Was Built
1. **Schema v3 Migration & Mapping v1.1**
   - Added `0003_analysis_academy_dossier.sql` (`calculation_run`, `calculation_result`, `dossier`, `dossier_version`, `academy_progress`) with pre-migration snapshot & rollback test.
   - Added mapping v1.1 aliases (`net_income_common`, `tax_expense`, `other_fx_cash_effects`, `liabilities_plus_equity`) while preserving `raw_label`.
   - Extended backup & restore (`infrastructure/backup.py`) to include `reports/` immutable dossier snapshots with SHA-256 verification.
2. **Pure 28-Digit Decimal Financial Calculation Engine (`domain/engine/`)**
   - Implemented all 14 D13 metrics (`REGISTRY_VERSION = "1.0.0"`): Broad NWC, Operating NWC, Current Ratio, Quick Ratio (`(cash + receivables) / current_liabilities`), Gross/Operating/Net Margins, Average-balance ROE/ROA/Accruals, Debt-to-Equity, Liabilities-to-Equity, YoY Revenue Growth, and Cash Conversion.
   - Enforced G006 (missing opening balance → `N/A`, never substitutes closing balance), zero denominator → `N/A`, negative denominator → `Qualified` with numeric value + explanation, explicit `0` distinct from `Missing`, and mixed currency/scope/period-type → `Blocked`.
   - Single authoritative `FinancialsView` query feeds tables, KPI cards, charts, bridges, Formula/Source Inspector, CSV/XLSX exports, and A4 PDF snapshots, with automatic stale banners after upstream Data Desk corrections.
3. **Financials Tab, Charts, Formula Inspector & Contextual Academy MVP (`presentation/`)**
   - Live **Financials** tab in approved Private Bank Direction A theme (ivory `#FBF8F1`, burgundy `#781D35`, brass `#C9A24D`, mandate green `#177653`, adverse `#B94B50`, no gradients/3D/undisclosed dual axes). **Research** tab remains `PLANNED` until Level 09.
   - Multi-period Statements (Reported / Common-Size % / YoY %), 14-metric Ratios & Metrics table, flat 2D Charts & Bridges (Trend, Common-Size, Working-Capital Bridge, Profit-to-Cash Bridge with PNG/CSV export).
   - Right-panel **Formula Inspector** + **Source Inspector** disclosing formula, version, status, operands, period, source filename, locator, and SHA-256.
   - Contextual **Learn** cards & interactive exercises per metric stored exclusively in `academy_progress` (verified zero writes to `fact`).
4. **First Research Dossier & Immutable A4 PDF Export**
   - Opened from the **Financials** tab; owner view defaults to `"No view"` (never auto-generates Buy/Sell).
   - Exports read-only (`0o444`) versioned 3-page A4 PDF + companion editable CSV & XLSX + `manifest.json` under `workspaces/<kind>/reports/<dossier_id>/v<n>/`.
   - Verified saved PDF hash stays intact after later upstream Data Desk corrections while flagging `"Newer revision available"`.

## Acceptance Status
- **Level 02 (`P02-01`..`P02-05`):** Recorded as `ACCEPTED` per owner approval on 21 Dec 2026 at 15:37 (UTC+3).
- **Level 03 (`P03-01`..`P03-04`):** Evidence populated; status left `NOT RUN` pending owner review & acceptance.
- **Not run:** Omarchy/Wayland/4 GB RAM laptop verification on owner's hardware.
