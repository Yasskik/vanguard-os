# VANGUARD OS — Level 04 Plan: Forecasting and Corporate Valuation (Part A)

- **Status:** Proposed plan, awaiting owner approval. Nothing in Level 04 has been implemented.
- **Prepared:** 21 December 2026, about 16:10 (Damascus time, UTC+3).
- **Scope of this step:** Level 04 Part A only (preflight and read-only plan). Prompt: `prompts/04_Forecasting_and_Corporate_Valuation.md`.
- **Acceptance IDs:** P04-01, P04-02, P04-03, P04-04.
- **Owner message (21 Dec 2026, 16:03 UTC+3):** "Proceed", in reply to "If Level 03 looks good, say 'Proceed' and I'll prepare the Level 04 plan (Forecasting and Corporate Valuation) for your approval before building." This plan treats Level 03 as **ACCEPTED by the owner**. The acceptance will be recorded in `CURRENT_STATE.md` and `docs/ACCEPTANCE_MATRIX.csv` when Part B starts; the repo and kit were not modified during Part A.
- **Part B approval:** still needed. Approving this plan is separate from approving the plan's preparation.

## 0. Plain-language summary (read this first)

Level 03 showed what the company reported in the past. Level 04 adds two new abilities: **looking forward** (forecasting) and **estimating value** (valuation). Forecasts and valuations are **not facts**. They are "what if" calculations built from assumptions that you choose and explain.

1. **Scenarios ("what if" cases).** You create named cases: Base, Adverse, Favorable, or Custom. Each case keeps a history of saved versions (revisions). Every assumption (for example "revenue grows 10% a year") stores its value, unit, basis, source or reason, and author.
2. **Three-statement forecast.** Starting from the latest reconciled historical year (FY2025 for the demo company), the app projects the income statement, balance sheet and cash flow for each future year (default 5 years): revenue, costs, tax, receivables, inventory, payables, fixed assets, capex, depreciation, debt, interest and dividends.
3. **The forecast must balance.** In every forecast year, assets must equal liabilities plus equity, and cash must roll forward correctly. If the historical statements do not reconcile, the forecast cannot be "Ready".
4. **No hidden plug.** If a year runs out of cash, the app shows the shortfall as a **negative cash warning**. It never borrows money automatically to make the balance sheet balance. If you want financing, you add an explicit financing event with an amount, rate and reason.
5. **Valuation (DCF).** The app computes free cash flow to the firm (FCFF), discounts the forecast years and a terminal value at a discount rate (WACC) that you enter with its source, and gets enterprise value (EV). It then bridges EV to equity value per share: EV + excess cash and other non-operating assets − debt − other claims, divided by a positive, dated share count.
6. **Safety rules.** If WACC is not greater than the terminal growth rate, the terminal value is Blocked (golden case G010). A missing or zero share count is Blocked. Cash counted twice is Blocked. A missing or stale market price makes the price comparison Qualified, never invented.
7. **Sensitivity heatmap.** A grid showing value per share for combinations of WACC and terminal growth. Invalid combinations are hatched and labelled "N/A", never filled in. Each cell equals a full re-run with those inputs.
8. **Comparison, staleness and snapshots.** You can compare scenarios side by side. If you edit an assumption or a historical statement is corrected, the live forecast and valuation are marked **Stale**. Saved snapshots keep exactly the assumptions, dates and results they had.
9. **Academy and exports.** Learn cards for FCFF, DCF, invalid terminal value and unsupported comparisons. Exports of results and the input trail as CSV/XLSX, plus an optional A4 PDF valuation snapshot.
10. **Where it lives.** Forecasting opens as a "Forecast" sub-tab inside **Financials**; the **Valuation** tab becomes live for corporate DCF. Banking valuation (DDM, residual income) stays for Level 05.
11. **No new libraries needed.** Charts (`PySide6.QtCharts`), PDF writing (`QPdfWriter`), PDF checking (`QPdfDocument`) and XLSX (`openpyxl 3.1.5`) are already installed.
12. **Still not tested on your laptop:** Omarchy, Wayland and the real 4 GB RAM limit.

## 1. Prerequisites and Level 03 evidence check

| Check | Evidence found | Result |
|---|---|---|
| Level 03 accepted | Owner "Proceed" on 21 Dec 2026 16:03 (UTC+3) to preparing Level 04 after "If Level 03 looks good…" | Treated as accepted; to be recorded at Part B start |
| Level 03 evidence | `evidence/level-03/EVIDENCE.md`, `HANDOFF-level-03.md` (REVIEW at handoff), 7 screenshots, sample A4 dossier PDF + CSV + XLSX | Present |
| Regression suite | `QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q` → 52 passed (exit 0) | Met |
| Repo state | `git status` clean; HEAD `6431d59`; no remotes | Met |
| Kit integrity | `sha256sum -c MANIFEST.sha256` in `/workspace/vanguard-intake` → all OK | Met |
| Historical inputs | Demo `DEMO-CORP` FY2024/FY2025 reconciled revisions (Ready), with source locators B01/I01/C01 | Met (synthetic only) |
| Registry, stale hook, snapshots | Level 03 registry v1.0.0, `calculation_run`/`calculation_result`, `stale_marker`, immutable dossier snapshots | Present and reusable |
| Golden fixtures | `fixtures/golden_cases.json`: G008 (FCFF), G009/G010 (terminal value), G011 (DCF EV), G012 (equity bridge) | Present |

**Fixture limits found (not blockers):**

- Depreciation 40, capex 80 and dividends 0 are given for **FY2025 only**; FY2024 has none. The forecast base year will be FY2025.
- Depreciation is disclosed only in the cash-flow note; operating expenses are shown as one line.
- There is **no share count** anywhere in the fixtures, and the `security` table has no shares-outstanding column. Share count will be a dated, sourced valuation input.
- `synthetic_observations.csv` has fictional prices (DEMO-SEC 130 on 2025-12-30, 132 on 2025-12-31), but market observations are a Level 07 feature. In Level 04 the price reference is entered manually with its date.
- There is no golden forecast fixture. A hand-calculated forecast fixture will be added (section 3.3), computed independently of the code.

**Preflight libraries (checked by import in `.venv`):**

| Need | Available | Notes |
|---|---|---|
| Charts and heatmap | `PySide6.QtCharts` plus `QPainter` for the heatmap grid | Already used in Levels 00 and 03 |
| PDF snapshot | `PySide6.QtGui.QPdfWriter` + `QPainter` | Same as the Level 03 dossier |
| PDF checking | `PySide6.QtPdf.QPdfDocument` | Page count and text read-back |
| XLSX / CSV | `openpyxl` 3.1.5 / standard library | Already approved |
| Math | Python `decimal` (28-digit context) | Pure domain, no float |

**Conclusion: no new dependency is needed.**

## 2. Scope

### In scope (Level 04)

- Scenario registry: Base, Adverse, Favorable, Custom; revisioned assumptions with value, unit, basis, source or rationale, author; historical input IDs and base year.
- Integrated annual three-statement forecast: revenue, costs, EBIT, interest, tax, net income; receivables, inventory, payables (operating working capital); net fixed assets with capex and depreciation; debt schedule with explicit draws, repayments and financing events; dividends; cash roll-forward; equity roll-forward.
- Historical check gate; reconciliation of every forecast period (balance sheet and cash); visible negative cash / funding deficit; no automatic plug.
- Diagnostics: reconciliation differences, negative cash, debt changes, unsustainable margin or growth flags, assumptions outside the historical range, terminal-year normalization note.
- FCFF per forecast year; DCF with year-end discounting; Gordon terminal value with WACC > g check; optional exit-multiple terminal value (separately justified); terminal-year normalization option.
- WACC / discount-rate input with source, currency and nominal/real basis; compatibility checks.
- Enterprise-to-equity bridge with individually sourced items and double-count prevention; positive dated diluted share count; value per share; dated manual price reference and comparison status.
- Comparable multiples (P/E, EV/EBITDA, EV/Revenue) from manually entered, dated peer inputs, with eligibility and missing/negative denominator rules.
- Two-variable sensitivity heatmap with invalid cells labelled.
- Scenario comparison, input/assumption inspector, versioned calculation runs with deterministic hashes, stale invalidation, immutable snapshots with exports.
- Academy cards for FCFF, DCF, invalid terminal, unsupported comparisons; isolated progress.
- End-to-end verification: history → forecast → valuation, including failed history, negative cash, stale after assumption edit, explicit financing, missing market quote.

### Out of scope (later levels)

- Bank forecasting, DDM, residual income (Level 05).
- Credit debt schedules and DSCR (Level 06).
- Market data import, peer screens, FX/CPI series (Level 07).
- Full Research workspace and report authoring (Level 09).
- Segment-level revenue forecasts (no segment data in fixtures).
- Quarterly or interim forecasts (annual only, as in Level 03).
- Any live price feed, automatic Buy/Hold/Sell, or statistical confidence intervals.

## 3. Forecasting and valuation engine design

All engine code is **pure domain**: `Decimal` only, no Qt, no SQLite. Every result carries model version, operands, dependency revision IDs, status (Ready / Qualified / Blocked / N/A / Stale), warnings and an input hash, reusing the Level 03 `MetricResult` pattern.

### 3.1 Assumptions and provenance

- Each assumption stores: key, value (Decimal string), unit (fraction, days, currency, count), basis (historical-derived, scenario, manual), source or rationale, author, period (all years or one year), and scenario revision.
- Historical-derived defaults (for example FY2025 growth 25%, COGS ratio 60%) are **suggestions** shown with their source fact IDs; they become assumptions only when you accept or edit them.
- A missing assumption makes the dependent line N/A or Blocked with a message; it is never silently set to zero. An explicit 0 (for example dividends 0) is stored and shown as 0.

### 3.2 Forecast model (per forecast year t; base year = FY2025)

| Line | Formula (default driver) |
|---|---|
| Revenue | Revenue(t−1) × (1 + growth_t) |
| COGS | Revenue_t × COGS ratio_t |
| Operating expenses | Revenue_t × opex ratio_t (includes depreciation as reported) |
| EBIT | Revenue − COGS − operating expenses |
| Interest | Opening debt_t × interest rate_t |
| Tax | max(EBT, 0) × tax rate_t (no tax benefit on losses unless explicitly assumed) |
| Net income | EBIT − interest − tax |
| Receivables | Revenue_t × DSO_t / 365 |
| Inventory | COGS_t × DIO_t / 365 |
| Payables | COGS_t × DPO_t / 365 |
| Depreciation | Opening net fixed assets_t × depreciation rate_t |
| Capex | Revenue_t × capex ratio_t (or fixed amount) |
| Net fixed assets | Opening + capex − depreciation |
| Debt | Opening + explicit draws − explicit repayments (+ explicit financing events) |
| Dividends | Explicit amount, or payout ratio × net income if positive |
| Equity | Opening + net income − dividends + explicit equity issuance |
| Cash | Opening cash + CFO + CFI + CFF. CFO = NI + depreciation − Δ receivables − Δ inventory + Δ payables; CFI = −capex; CFF = draws − repayments − dividends + equity issuance |
| Checks | Assets − liabilities − equity = 0 (within tolerance); cash roll-forward identity |

- **Negative cash:** shown as a deficit with a warning; forecast status Qualified; no borrowing is added. An explicit financing event (amount, rate, year, reason) can be added by the user and appears in the debt schedule.
- **Historical gate:** the base-year revision must be Ready and reconcile (balance sheet and cash). Otherwise the forecast cannot be Ready; it can be viewed as Draft with the reason.
- **Diagnostics:** growth above 50%, margin outside 0–100%, driver outside the historical range (FY2024 to FY2025), debt falling below zero after repayments (Blocked), terminal year flagged for normalization.

### 3.3 Hand-calculated forecast fixture (proposed, independently computed)

Base FY2025 DEMO-CORP. Assumptions: growth 10%, COGS ratio 60%, opex ratio 22%, interest 10% of opening debt, tax 20/70 of EBT, DSO/DIO/DPO from FY2025 (90/500, 60/300, 110/300), depreciation 40/300 of opening net fixed assets, capex 16% of revenue, no draws or repayments, dividends 0.

| 2026 line | Expected |
|---|---|
| Revenue / EBIT | 550 / 99 |
| Interest / tax / net income | 23 / 21.714286 / 54.285714 |
| Receivables / inventory / payables | 99 / 66 / 121 |
| Depreciation / capex / net fixed assets | 45.333333 / 88 / 382.666667 |
| Closing cash | 107.619048 |
| Total assets = liabilities + equity | 655.285714 |
| FCFF | 99 × (1 − 20/70) + 45.333333 − 88 − 4 = 24.047619 |

### 3.4 Valuation

- **FCFF_t** = EBIT_t × (1 − tax rate) + D&A_t − capex_t − Δ operating NWC_t. G008: 100 × 0.75 + 12 − 20 − 7 = 60.
- **Time convention:** cash flows at each forecast year end; discount factor (1 + WACC)^t for t = 1..n.
- **Terminal value** at end of year n = FCFF_n × (1 + g) / (WACC − g), only if WACC > g. G009: 1471.428571…; G010: WACC = g → Blocked. Terminal normalization option: normalized terminal FCFF (for example terminal capex = depreciation + growth), with the choice recorded.
- **Exit multiple** terminal value (optional, separately justified) = terminal EBITDA × multiple; shown beside Gordon, never mixed silently.
- **EV** = sum of PV(FCFF_t) + PV(TV). G011: 966.233766…
- **WACC input:** entered by the owner with source or rationale, currency, nominal or real basis, and date. A mismatch with cash-flow currency or basis → Blocked. No guessed WACC or beta.
- **Equity bridge:** equity value = EV + excess cash + other non-operating assets − debt − minority interest − other claims; value per share = equity value / diluted shares. G012: (1000 + 100 − 300 − 50) / 10 = 75. Each item is stored with source and date.
- **Double-count prevention:** the same source fact or item cannot appear in two bridge lines; operating cash is not added as excess cash unless the user states the split.
- **Shares:** positive, dated diluted share count required; missing, zero or negative → Blocked.
- **Price reference:** manual, dated, currency-aligned price; missing → comparison N/A; older than the staleness limit (proposed 90 days before the valuation date) → Qualified. Upside/downside is a conditional comparison, never a Buy/Sell label.
- **Comparables:** P/E, EV/EBITDA, EV/Revenue from manually entered dated peer inputs with inclusion/exclusion reason; negative or zero earnings → P/E N/A; missing inputs → N/A; currency or period mismatch → not comparable.

### 3.5 Sensitivity, scenarios, staleness, snapshots

- Heatmap axes: WACC (rows) × terminal growth (columns), default 5 × 5 around the base inputs; output value per share or EV.
- Invalid cell (WACC ≤ g, missing input, blocked bridge) → hatched and labelled "N/A"; never interpolated. Each cell is computed by re-running the same engine with those inputs.
- Scenario comparison table across Base / Adverse / Favorable / Custom using each scenario's own revision; no mixing of inputs between cases.
- Deterministic input hash over scenario revision, assumption values, historical revision IDs, valuation inputs, model and registry versions.
- Stale: an assumption edit creates a new scenario revision; an upstream historical correction or superseding import marks dependent forecast and valuation runs Stale. Snapshots (saved runs and report files) stay unchanged and show "Newer revision available".

### 3.6 Golden and edge fixtures

- G008, G009, G010, G011, G012 exactly as supplied (tolerance 0.000001).
- New hand-calculated forecast fixture (3.3), plus cases for negative cash, failed history, explicit financing, missing/zero shares, double-counted cash, missing price, stale price, negative earnings for P/E, missing assumption, and explicit 0 vs missing.

## 4. Data model and migrations

Proposed **schema v4** (`0004_forecast_valuation.sql`), additive only:

| Table | Purpose |
|---|---|
| `scenario` | issuer, name, kind (Base/Adverse/Favorable/Custom), created_at |
| `scenario_revision` | scenario, revision_no, base revision IDs (JSON), base year, horizon, model version, reason, created_at |
| `assumption` | scenario revision, key, period, value_text, unit, basis, source or rationale, author |
| `financing_event` | scenario revision, year, kind (draw/repayment/equity), amount, rate, reason |
| `forecast_run` | scenario revision, status, input_hash, model version, historical revision IDs, stale flag, result JSON |
| `valuation_input` | issuer, scenario revision, WACC + source/basis/currency/date, g, terminal method, bridge items JSON, shares + date, price + date |
| `valuation_run` | valuation input, forecast run, status, input_hash, result JSON, stale flag |
| `model_snapshot` | immutable snapshot of a forecast/valuation run with assumptions, dates, file paths and SHA-256 |

- **Migration:** uses the existing migration runner, which takes a pre-migration snapshot (`*.pre-migrate`) and leaves the original DB usable on failure.
- **Rollback plan:** restore the pre-migration snapshot (schema v3). Tested by migrating v3 → v4, checking the new tables, then restoring the snapshot and confirming v3 is intact. v4 only adds tables, so no existing data is rewritten.
- Backup/restore already includes `reports/`; Level 04 snapshots are stored there too.

## 5. Affected files (proposed)

- New: `src/vanguard/domain/forecast/` (`assumptions.py`, `model.py`, `checks.py`), `src/vanguard/domain/valuation/` (`fcff.py`, `dcf.py`, `bridge.py`, `multiples.py`, `sensitivity.py`), registry entries for forecast and valuation formulas.
- New: `src/vanguard/infrastructure/migrations/0004_forecast_valuation.sql`; `repositories/forecast_repo.py`.
- New: `src/vanguard/application/forecasting.py`, `application/valuation.py`.
- New: `src/vanguard/presentation/forecast.py`, `presentation/valuation.py`, heatmap widget in `presentation/charts.py`.
- Changed: `presentation/shell.py` (Valuation tab live; Forecast sub-tab in Financials), `presentation/financials.py`, `infrastructure/export.py` (forecast/valuation trace exports), `infrastructure/pdf_report.py` (valuation snapshot), `application/academy.py` (new lessons), version bump to `0.4.0`.
- Tests: `tests/unit/test_level04_forecast.py`, `tests/unit/test_level04_valuation.py`, `tests/integration/test_level04_scenarios_snapshots.py`, `tests/e2e/test_level04_ui.py`; update tab-state assertions in `tests/e2e/test_shell.py` and schema version assertions.

## 6. UI design (approved Private Bank look)

- **Look:** ivory `#FBF8F1` background, white surfaces, burgundy `#781D35` headings and selection, brass `#C9A24D` rules, semantic green `#177653` and adverse `#B94B50` on charts and warnings, Libre Baskerville / Inter / JetBrains Mono / IBM Plex Sans Arabic. No gradients, no 3D charts, no undisclosed dual axes, no interpolation of missing records.
- **Financials → Forecast sub-tab:** scenario selector (Base / Adverse / Favorable / Custom), revision selector, horizon (default 5), assumption editor grid (value, unit, basis, source/rationale, author), explicit financing events list, "Run forecast" button, historical gate banner, negative cash warning banner, stale banner.
- **Forecast table:** historical years followed by forecast years, separated by a brass divider and a "Forecast" label; income statement, balance sheet, cash flow; reconciliation difference row per year (0 shown as 0; failures in adverse colour with text).
- **Forecast charts:** revenue, margins, cash, leverage and FCFF by year; scenario comparison grouped bars. Historical and forecast series are distinguished by label and pattern, not by invented points.
- **Valuation tab (corporate):** WACC and terminal inputs with source fields, DCF table (FCFF, discount factor, PV, terminal value), EV → equity bridge waterfall with each item and its source, value per share, dated price reference with comparison status, range display across scenarios, sensitivity heatmap.
- **Heatmap:** text-labelled cells, diverging scale from adverse to green around the base value, hatched "N/A" cells for invalid parameters, axis labels with units.
- **Inspector (right panel):** the selected assumption or result shows formula, version, operands, scenario revision, historical input IDs, source, hash, status and warnings, plus a Learn button.
- **Honest states:** empty ("Create a scenario"), blocked (reason shown), stale, demo (SAMPLE MODE). No fake controls; no generated Buy/Hold/Sell.

## 7. Part B implementation sequence (after approval)

1. Record Level 03 as ACCEPTED in `CURRENT_STATE.md` and `docs/ACCEPTANCE_MATRIX.csv` (`P03-01`..`P03-04`), keeping laptop checks Not run.
2. Schema v4 migration with snapshot and rollback test; forecast repository.
3. Forecast domain engine: assumptions, three-statement model, checks, diagnostics; hand-calculated fixture tests.
4. Valuation domain engine: FCFF, DCF, terminal rules, bridge, multiples, sensitivity; G008–G012 and edge tests.
5. Application services: scenario revisions, runs with hashes, stale invalidation, snapshots, exports.
6. Forecast UI in the Financials sub-tab: assumption editor, forecast table and charts, warnings.
7. Valuation tab UI: DCF, bridge, range, heatmap, inspector.
8. Academy cards for FCFF, DCF, invalid terminal, unsupported comparisons.
9. End-to-end test: history → forecast → valuation → edit assumption (stale) → snapshot unchanged → backup → restore; failed history, negative cash, explicit financing, missing quote.
10. Full regression, lint, format, type check, install, offline launch; screenshots and visual inspection; evidence and handoff (status REVIEW).

## 8. Proposed commands

```bash
cd /workspace/vanguard-os
QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q tests/unit/test_level04_forecast.py tests/unit/test_level04_valuation.py
QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q            # full regression (Levels 01-04)
.venv/bin/ruff check src tests
.venv/bin/ruff format --check src tests
.venv/bin/mypy src
bash packaging/install.sh --prefix /tmp/vg-l04-prefix
unshare -rn env QT_QPA_PLATFORM=offscreen VANGUARD_DATA_DIR=/tmp/vg-l04 /tmp/vg-l04-prefix/bin/vanguard-os diagnose --workspace demo
unshare -rn env QT_QPA_PLATFORM=offscreen VANGUARD_DATA_DIR=/tmp/vg-l04 timeout 4 /tmp/vg-l04-prefix/bin/vanguard-os
(cd /workspace/vanguard-intake && sha256sum -c MANIFEST.sha256 --quiet)
```

**Manual demo (owner):** open Demo workspace → DEMO-CORP → Financials → Forecast → create Base scenario → accept suggested drivers → run → check balance and cash → add an Adverse case with negative cash → see the warning → Valuation → enter WACC with source, g, bridge items, dated shares → see EV, equity value per share, heatmap with hatched invalid cells → save snapshot → edit an assumption → live result Stale, snapshot unchanged → Learn card for DCF.

## 9. Acceptance criteria mapped to P04

| ID | Requirement | Measurable check |
|---|---|---|
| P04-01 | Integrated forecast reconciles; history blocks Ready; no financing plug | Hand-calculated fixture matches per line; every year balance difference = 0; failed history → not Ready; negative cash → visible deficit; no automatic debt/cash entry; explicit financing appears as an event |
| P04-02 | FCFF, DCF, equity bridge valid; denominators blocked | G008–G012 within 0.000001 and expected status; WACC ≤ g Blocked; missing/zero shares Blocked; double-counted cash Blocked |
| P04-03 | Scenario/heatmap cells reproduce run; compare only suitable methods | Selected heatmap cell equals full re-run; invalid cells labelled N/A; scenario comparison uses each case's own revision; negative earnings P/E N/A |
| P04-04 | Assumption changes stale prior live results; snapshots reproduce | Edit assumption → prior live run Stale; upstream correction → Stale; saved snapshot hash and values unchanged; report preserves assumptions and dates |

## 10. Assumptions and risks

| Assumption / risk | Mitigation |
|---|---|
| Forecast drivers are simplified (no segment data) | Document model limits in UI and exports |
| Depreciation disclosed only in the cash-flow note | Use the note value for D&A; disclose |
| No share count in fixtures | Dated, sourced manual input; missing → Blocked |
| WACC inputs are owner judgements | Require source/rationale; no defaults presented as facts |
| Terminal value dominates DCF | Show terminal share of EV and sensitivity |
| Interest depends on debt, debt on cash | Interest on opening debt only (documented, no circularity) |
| Stale propagation across scenarios | Dependency IDs stored per run; tests |
| UI density at 1024 px | Responsive checks and screenshots |
| 4 GB RAM laptop | Bounded data; laptop test still Not run |

## 11. Decisions needing Yamen's approval

1. **Level 04 plan and Part B execution.** Recommended: approve as written.
2. **Where forecasting lives.** Recommended: "Forecast" sub-tab inside Financials (M05 is a Financials module); make the **Valuation** tab live for corporate DCF.
3. **Forecast drivers.** Recommended: growth, COGS ratio, opex ratio, tax rate, interest on opening debt, DSO/DIO/DPO (365 days), depreciation rate on opening net fixed assets, capex ratio, dividends amount or payout; default horizon 5 annual years.
4. **Tax on losses.** Recommended: tax = 0 when EBT ≤ 0 (no tax benefit) unless you explicitly assume one.
5. **Negative cash.** Recommended: show the deficit, status Qualified, never auto-finance; financing only through explicit events.
6. **Terminal value.** Recommended: Gordon growth by default with WACC > g required; optional exit multiple shown separately; terminal normalization optional and recorded.
7. **Discount rate.** Recommended: WACC entered by you with source, currency and nominal/real basis; no computed or guessed WACC.
8. **Cash in the bridge.** Recommended: cash added once as excess cash only when you state it; duplicates blocked.
9. **Price reference.** Recommended: manual dated price; missing → N/A; older than 90 days → Qualified; no Buy/Sell.
10. **Comparables.** Recommended: manual dated peer inputs with inclusion reason; full peer screens stay in Level 07.
11. **Valuation snapshot export.** Recommended: A4 PDF snapshot plus CSV/XLSX trace, stored in `reports/`.
12. **Dependencies.** Recommended: no new dependency.
13. **Commits.** Recommended: local checkpoint commits allowed; no remote, no push until finished.

## 12. Not run (with reasons)

- Level 04 implementation and tests: not started; awaiting approval.
- Omarchy laptop check, Wayland, real 4 GB RAM limit: still Not run; no owner results received.
- Owner pilot with real local documents: optional, outside the repo, not run.
