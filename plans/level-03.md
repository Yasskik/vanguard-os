# VANGUARD OS — Level 03 Plan: Historical Financials, Academy and First Dossier (Part A)

- **Status:** Proposed plan, awaiting owner approval. Nothing in Level 03 has been implemented.
- **Prepared:** 21 December 2026, about 15:35 (Damascus time, UTC+3).
- **Scope of this step:** Level 03 Part A only (preflight and read-only plan). Prompt: `prompts/03_Historical_Financials_and_First_Dossier.md`.
- **Acceptance IDs:** P03-01, P03-02, P03-03, P03-04.
- **Owner message (21 Dec 2026, 15:28 UTC+3):** "Proceed", in reply to "If Level 02 looks good, say the word and I'll prepare the plan for Level 03 (Historical Financials and First Dossier) and send it for your approval before building." This plan treats Level 02 as **ACCEPTED by the owner**. The acceptance will be recorded in `CURRENT_STATE.md` and `docs/ACCEPTANCE_MATRIX.csv` when Part B starts; the repo was not modified during Part A.
- **Part B approval:** still needed. Approving this plan is separate from approving the plan's preparation.

## 0. Plain-language summary (read this first)

Level 02 put the company's reported numbers into the app, linked to their source documents and checked for errors. Level 03 turns those stored numbers into **analysis**, **lessons**, and a **first report**.

1. **Financials tab:** shows the balance sheet, income statement and cash flow side by side for each year, from the stored, source-linked revisions. You can switch between "as reported" and "restated", and between the normal view, common-size (percent of total) and year-over-year growth.
2. **Ratios:** cards and a table for liquidity (current and quick ratio), working capital, leverage, profitability margins, ROA and ROE, and cash conversion. Every ratio shows its formula, the exact input numbers it used and where each input came from.
3. **Charts:** revenue and profit trends, statement-structure bars, a working-capital bridge and a profit-to-cash bridge. Missing data shows as a gap, never as zero. Charts, tables, tooltips, exports and the report all read the **same calculation result**, so they always agree.
4. **Stale results:** if a statement is corrected later, any analysis or live result built on the old version is labelled **Stale**. Saved reports stay exactly as they were.
5. **Academy (Learn):** each implemented ratio has a "Learn" button with definition, equation, the real inputs used, a worked synthetic example and a short exercise. Practice results are stored separately and can never change company data.
6. **First Dossier:** a draft research report where you write your own thesis, evidence, limitations and conclusion. It exports an **A4 PDF** with the VANGUARD OS look, the values, sources and pages, model version and quality status, plus editable **CSV/XLSX** companion files. The app never writes a Buy/Sell recommendation.
7. **No new libraries needed.** Charts (`PySide6.QtCharts`), PDF writing (`QPdfWriter`), PDF checking (`QPdfDocument`) and XLSX writing (`openpyxl`) are already installed.
8. **Still not tested on your laptop:** Omarchy, Wayland and the real 4 GB RAM limit.

## 1. Prerequisites and Level 02 evidence check

| Check | Evidence found | Result |
|---|---|---|
| Level 02 accepted | Owner "Proceed" on 21 Dec 2026 15:28 (UTC+3) to preparing Level 03 after "If Level 02 looks good…" | Treated as accepted; to be recorded at Part B start |
| Source-linked validated revisions exist | Demo workspace seeds `DEMO-CORP`: FY2024 rev 1 **Ready** (25 facts), FY2025 rev 1 **Ready** (28 facts), linked to `synthetic_corporate_source.md` (B01/I01/C01) | Met (synthetic only) |
| Level 02 suite | `QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q` → 44 passed | Met |
| Repo state | `git status` clean; HEAD `da1a36f`; no remotes | Met |
| Kit integrity | `cd /workspace/vanguard-intake && sha256sum -c MANIFEST.sha256 --quiet` → exit 0 | Met |
| Level 02 evidence files | `evidence/level-02/EVIDENCE.md`, `HANDOFF-level-02.md` (REVIEW at handoff), 5 screenshots | Present |
| Stale hook | `stale_marker` table written on corrections/superseding imports (Level 02) | Present; Level 03 will read and resolve it for derived results |
| ADR-001, ADR-002 | Approved 21 Dec 2026 14:19 | Met |

**Finding to fix in Level 03 (not a blocker):** four fixture labels are stored as *unmapped* facts because the taxonomy uses different IDs: `net_income_common` (taxonomy `net_income`), `tax_expense` (`taxes`), `other_fx_cash_effects` (`other_cash`) and `liabilities_plus_equity` (`total_liabilities_and_equity`). ROE and margins need net income, so Level 03 will add these aliases as a new mapping version, without changing the stored raw labels.

**Preflight libraries (checked by import in `.venv`):**

| Need | Available | Notes |
|---|---|---|
| Charts | `PySide6.QtCharts` (QChart, QLineSeries, QBarSeries, QChartView) | Already used in the Level 00 spike |
| PDF writing | `PySide6.QtGui.QPdfWriter` + `QPainter` + `QTextDocument` | Vector text, embedded fonts, A4 page size |
| PDF checking | `PySide6.QtPdf.QPdfDocument` | Read back pages and text in tests |
| Printing | `PySide6.QtPrintSupport.QPrinter` | Not required |
| XLSX companion | `openpyxl` 3.1.5 | Approved and pinned in Level 02 |
| CSV companion | Python standard library | — |
| Box-only tools | Chrome, LibreOffice, WeasyPrint on the box | Only for inspecting the plan PDF / rendered dossier during QA; not runtime dependencies |

**Conclusion: no new dependency is needed** for charts, the A4 PDF Dossier or the companion exports.

## 2. Scope

### In scope (Level 03)
- Formula registry (versioned) and typed `MetricResult` with inputs, version, status, warnings and lineage.
- Historical statement viewer: balance sheet, income, cash flow; annual periods; as-reported / restated (latest non-superseded revision) selection; reported, common-size and year-over-year modes.
- Metrics: statement totals and reconciliations (FS.BS, FS.CASH), net working capital (FS.NWC), current ratio (FS.CURRENT_RATIO), quick ratio, gross / operating / net margin (FS.MARGINS), ROA, ROE (FS.ROE), leverage (liabilities / equity, debt / equity), YoY growth, cash conversion (CFO / net income), accruals ratio (simple: (net income − CFO) / average total assets).
- Charts: trend lines, grouped period bars, common-size stacked bars, working-capital bridge and profit-to-cash waterfall.
- Formula/Source Inspector in the right panel for every metric and chart point.
- Stale handling for derived results when an upstream revision is superseded.
- Academy MVP: Learn card per implemented metric, synthetic worked example, exercises with feedback, local progress isolated from company data, explanation of broad vs operating working capital.
- Research MVP: draft dossier (thesis, evidence citations, limitations, conclusion, selected revisions), A4 PDF snapshot with manifest, companion CSV/XLSX.
- Backup/restore extended to dossier snapshot files.
- Synthetic first-company walkthrough: import → validation → analyze → Learn → draft report → snapshot → restore.

### Out of scope (later levels)
- Forecasts, DCF, valuation, bank metrics, credit, screener, portfolio (Levels 04–08).
- Peer benchmark comparison (needs Level 07 market data).
- Equity-changes statement and segment trends (no fixture data; shown as "not available").
- Interim/quarterly YTD conversion (not supported in Level 03; mismatched periods are blocked).
- Full Academy curriculum, spaced repetition, bilingual glossary add-on (Level 09).
- Full report authoring, versioned thesis history UI (Level 09); Level 03 does the first dossier only.
- In-app PDF preview (open in system viewer, as approved for Level 02).

## 3. Financial calculation engine design

### Principles
- **Pure domain:** `domain/engine/` has no Qt or SQLite imports (existing boundary test extended).
- **Exact Decimal:** values parsed from stored decimal TEXT; internal precision context of 28 digits; no intermediate rounding; display rounding only at presentation (ADR-002).
- **Zero vs missing:** explicit `0` is a real value; `Missing`/`NotApplicable`/`Invalid` produce a null result with a stated reason.
- **No plugs, no proxies:** e.g. ROE never substitutes closing equity when opening equity is missing (G006).

### Typed result
```text
MetricResult
  metric_id, formula_version
  value: Decimal | None        unit: XTS | x | fraction | percent | days
  status: Ready | Qualified | Blocked | N/A | Stale
  period_start, period_end, period_type, scope, basis, currency, scale
  operands: [Operand(account_id, fact_id, revision_id, value, state, source_id, locator, period)]
  dependency_revision_ids: [...]
  formula_text, warnings: [...]
  input_hash (canonical inputs + policy + formula version)
```

### Formula registry (baseline for Level 03, D13 approval requested)

| ID | Formula | Period rule | Edge cases |
|---|---|---|---|
| FS.NWC | current_assets − current_liabilities | Same date | Missing input → N/A |
| FS.CURRENT_RATIO | current_assets / current_liabilities | Same date | Denominator 0 → N/A (G007); negative → N/A + warning |
| FS.QUICK_RATIO | (cash + receivables) / current_liabilities | Same date; definition disclosed | Same as current ratio |
| FS.MARGINS (gross, operating, net) | profit / revenue | Same period and type | Revenue ≤ 0 → N/A; period/scope mismatch → Blocked |
| FS.ROE | net_income_common / average(opening, closing equity) | Opening = prior annual closing, same scope/basis | Opening missing → N/A (G006); average ≤ 0 → Qualified, value shown with explanation |
| FS.ROA | net_income / average(opening, closing total assets) | Same as ROE | Same as ROE |
| FS.LEVERAGE | total_liabilities / equity; debt / equity | Same date | Equity ≤ 0 → Qualified, explained, not hidden |
| FS.GROWTH | (current − prior) / abs(prior) | Comparable annual periods | Prior ≤ 0 → Qualified; missing prior → N/A |
| FS.COMMON_SIZE | line / base (total assets or revenue) | Same period | Base ≤ 0 → N/A |
| FS.CASH_CONVERSION | CFO / net_income | Same period | Net income ≤ 0 → Qualified |
| FS.ACCRUALS | (net_income − CFO) / average total assets | Same period | Average ≤ 0 → Qualified |

Golden fixtures from `fixtures/golden_cases.json` (expected values are never edited):
- G001 FS.BS = 0 Ready; G002 difference 1 > 0.01 → Blocked; G003 FS.CASH = 0 Ready.
- G004 FS.NWC = 140 Ready (2024 fixture = 100).
- G005 FS.ROE = 0.222222222222 Ready; G006 opening equity missing → value null, N/A.
- G007 current ratio with denominator 0 → null, N/A.
- Synthetic corporate source: 2025 current ratio = 250/110 = 2.2727…; 2025 ROE = 22.2222…%.

New independent edge fixtures (added in `fixtures/level-03/`, synthetic): negative equity, negative revenue, zero revenue, missing CFO, quarterly flow mixed with annual balance, consolidated vs standalone mismatch, currency mismatch, restated revision superseding an earlier one.

### Period and eligibility rules
- Annual periods only in Level 03. A flow (income/cash flow) is never combined with a balance from a different period type.
- Averages use opening and closing balances of the same scope, basis and currency.
- "As reported" = the original revision of the period; "Restated" = the latest non-superseded revision. Comparisons never mix bases silently.
- Upstream revision status Draft/Blocked → derived metrics Blocked (failed input blocks Ready).

### Stale invalidation
- When a correction or new import supersedes a revision, Level 02 writes `stale_marker`.
- Level 03 records each calculation run with its `dependency_revision_ids`. On load, any run depending on a superseded revision is shown **Stale** with the reason.
- Saved dossier snapshots are immutable and keep their original values; the dossier list shows "newer revision available" beside them.

## 4. Data model and migrations

Proposed **schema v3** (`0003_analysis_academy_dossier.sql`):

| Table | Key columns | Purpose |
|---|---|---|
| `account_alias` (data only) | alias_norm, account_id, mapping_version = 1.1 | Map the four fixture aliases listed in section 1 |
| `calculation_run` | id, issuer_id, revision_ids_json, policy_json, registry_version, input_hash, created_at | Deterministic run record |
| `calculation_result` | id, run_id, metric_id, formula_version, value_text (nullable), unit, status, operands_json, warnings_json | Stored results for lineage and stale checks |
| `dossier` | id, issuer_id, title, author, status (Draft/Snapshot), created_at | Research record |
| `dossier_version` | id, dossier_id, version_no, thesis, evidence_json, limitations, conclusion, view_label, revision_ids_json, snapshot_json, pdf_path, pdf_sha256, manifest_json, created_at | Immutable snapshot versions |
| `academy_progress` | lesson_id, content_version, attempts, correct, bookmarked, updated_at | Local learning progress (no company facts) |

- Academy answers are synthetic lesson data; practice never writes `fact` rows (tested).
- Report files live under `workspaces/<kind>/reports/<dossier_id>/v<n>/` (PDF, CSV, XLSX, manifest JSON) and are written read-only after hashing.

### Migration safety and rollback
- Take a verified pre-migration snapshot (existing backup mechanism) before v3.
- v3 is additive only (new tables + alias rows) and runs in one transaction with checksum; `foreign_key_check` and `integrity_check` after.
- Failure → rollback and restore snapshot; the v2 workspace stays usable.
- Downgrade = restore the pre-v3 snapshot (no automatic downgrade).
- Demo and real workspaces migrate separately.

## 5. Affected files (proposed)

| Path | Purpose |
|---|---|
| `src/vanguard/infrastructure/migrations/0003_analysis_academy_dossier.sql` | Migration v3 |
| `src/vanguard/domain/engine/registry.py` | Formula registry entries (definitions, eligibility, edge rules) |
| `src/vanguard/domain/engine/results.py` | `MetricResult`, `Operand`, status rules |
| `src/vanguard/domain/engine/metrics.py` | Pure Decimal metric implementations |
| `src/vanguard/domain/engine/periods.py` | Period/scope/basis comparability checks |
| `src/vanguard/domain/academy.py` | Lesson content model and exercise checking |
| `src/vanguard/application/financials.py` | Build statement views, ratio sets, chart datasets from one query |
| `src/vanguard/application/dossier.py` | Draft, snapshot, export, verify |
| `src/vanguard/application/academy.py` | Learn cards and progress use cases |
| `src/vanguard/infrastructure/repositories/analysis_repo.py` | Runs, results, dossiers, academy progress |
| `src/vanguard/infrastructure/charts.py` | QtCharts rendering from chart datasets (light/dark/print) |
| `src/vanguard/infrastructure/pdf_report.py` | A4 PDF via QPdfWriter/QPainter |
| `src/vanguard/infrastructure/export.py` | Companion CSV/XLSX with source references |
| `src/vanguard/infrastructure/backup.py` | Include report snapshot files in manifest |
| `src/vanguard/presentation/financials.py` | Financials tab |
| `src/vanguard/presentation/academy_card.py` | Learn card dialog |
| `src/vanguard/presentation/dossier.py` | Research draft/dossier screen (opened from Financials in Level 03; Research tab stays PLANNED until Level 09) |
| `src/vanguard/presentation/shell.py` | Make Financials live; Formula Inspector mode in right panel |
| `src/vanguard/app.py` | Extend screenshot capture for Level 03 views |
| `fixtures/level-03/*` | Synthetic edge fixtures |
| `tests/unit/test_engine_*.py`, `tests/integration/test_level03_*.py`, `tests/e2e/test_level03_ui.py` | Tests |

## 6. UI design (approved Private Bank look)

Tokens: ivory `#FBF8F1`, white surfaces, burgundy `#781D35`, brass `#C9A24D`, Libre Baskerville headings, Inter data, JetBrains Mono IDs. Chart semantic colours: positive `#177653`, adverse `#B94B50` (mandate); status is also shown with text/icons, never colour alone. No gradients, no shadows, no 3D charts, no undisclosed dual axes, no interpolation across missing records.

### Financials tab
- Header row: issuer, period selector, **As reported / Restated** toggle, view mode (**Reported / Common-size / YoY**), status badge of the selected revision.
- Statement viewer: rows = accounts (English label, Arabic label available), columns = periods; values right-aligned with tabular numerals; `Missing` shown as the word "Missing", never 0; totals in bold with a brass rule above.
- Ratio cards: one card per metric with value + unit, status pill (Ready / Qualified / N/A / Stale), period, and a **Learn** link. Clicking a card opens the Formula Inspector.
- Ratios trend table: metrics × periods, same values as cards.
- Charts area (tabs or stacked panels): Trend (revenue, EBIT, net income, CFO), Common-size structure (stacked bars, % of total assets), Working-capital bridge (waterfall from opening NWC to closing NWC by component), Profit-to-cash bridge (net income → +D&A → working-capital changes → CFO). Each chart shows title, unit, period basis, dataset revision and "missing = gap" note.
- Hover tooltip: exact value, unit, period, revision, status. Click a point/bar → inspector shows the underlying facts and sources.
- Export: chart PNG + plotted CSV; statement/ratio CSV/XLSX with source references.
- Narrow window: charts stack vertically; tables scroll horizontally; compact list alternative offered.

### Source / Formula Inspector (right panel)
- For a metric: formula text and version, each operand with value, state, period, source file, locator (e.g. B01), SHA-256 short form, revision number, warnings, status reason.
- "Open source file" (system viewer) and "Learn" buttons.
- For a fact: same as the Level 02 Source Inspector.

### Dossier screen
- Form: title, author, coverage date, selected revisions (shown read-only with status), thesis, supporting/contradicting evidence with source citations, limitations, conclusion, optional owner view label (Buy / Hold / Sell / No view) chosen **only by the owner**; default "No view".
- Actions: Save draft, Preview summary, Export dossier (PDF + CSV + XLSX), Open PDF in system viewer, Verify snapshot hash.
- Unresolved critical validation → export allowed only as clearly marked **Draft**; demo workspace exports carry a **SAMPLE** banner.

## 7. A4 PDF Dossier and companion exports

- **Engine:** `QPdfWriter` (A4, vector text, embedded Inter / Libre Baskerville / IBM Plex Sans Arabic), charts drawn as vector graphics from the same chart datasets.
- **Structure:** cover (VANGUARD OS wordmark, "Financial Research Workstation", company, title, coverage date, currency/as-of, author, SAMPLE banner in demo); executive thesis (owner's words); financial statements table; ratios table with status; trend and bridge charts; limitations and warnings; owner's conclusion; evidence appendix (source file, SHA-256, locator, revision); model/registry version; page numbers; AI-assisted development disclosure.
- **Immutability:** snapshot JSON + PDF are hashed (SHA-256) and recorded in `dossier_version` and a manifest JSON; later corrections create a new version and never change old files.
- **Companion data:** CSV and XLSX with the statement facts, ratios, operands and source references used by the PDF; formula-injection guard from Level 02 reused.
- **Verification:** reopen PDF with `QPdfDocument`, check page count, text content (values, sources, version), and compare values to the snapshot; render pages to PNG for visual inspection (table alignment, chart values, grayscale readability).
- **Backup:** report files added to the backup manifest with hashes; restore verifies them; missing/corrupt report file rejected.

## 8. Part B implementation sequence (after approval)

1. Record Level 02 ACCEPTED in `CURRENT_STATE.md` and `docs/ACCEPTANCE_MATRIX.csv`; copy this plan to `plans/level-03.md`.
2. Add fixture alias mapping (mapping version 1.1) + tests.
3. Engine: result types, registry, period rules; golden G001–G007 and edge tests.
4. Migration v3 with snapshot/rollback test.
5. Application `financials.py`: one query feeding statements, ratios, charts, exports; stale detection.
6. Financials tab UI: statement viewer, ratio cards, trend table, inspector wiring.
7. Charts with QtCharts: trend, grouped bars, common-size, bridges; tooltip/click to inspector.
8. Academy MVP: Learn cards, exercises, progress isolation.
9. Dossier draft + A4 PDF + companion CSV/XLSX + manifest; backup of report files.
10. Walkthrough test: import → validate → analyze → Learn → draft → snapshot → correct → old snapshot unchanged → backup → restore.
11. Screenshots (light/dark/narrow), visual inspection, evidence and handoff (status REVIEW).

## 9. Proposed commands

```bash
cd /workspace/vanguard-os
QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q tests/unit/test_engine_registry.py tests/unit/test_engine_metrics.py
QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q            # full regression (Level 01-03)
.venv/bin/ruff check src tests
.venv/bin/ruff format --check src tests
.venv/bin/mypy src
bash packaging/install.sh --prefix /tmp/vg-l03-prefix
unshare -rn env QT_QPA_PLATFORM=offscreen /tmp/vg-l03-prefix/bin/vanguard-os diagnose --workspace demo
unshare -rn env QT_QPA_PLATFORM=offscreen PYTHONPATH=src .venv/bin/python -m vanguard --data-dir /tmp/vg-l03 --workspace demo --screenshots evidence/level-03/screenshots
```

Manual demo for Yamen: open Demo workspace → Financials → DEMO-CORP → see FY2024/FY2025 statements, NWC 140, current ratio 2.27x, ROE 22.22% → click ROE to see formula and operands → Learn → change a fact via Data Desk correction → Financials shows Stale → Research draft → export PDF → correct again → old PDF hash unchanged.

## 10. Acceptance criteria mapped to P03

| ID | Requirement | Measurable check |
|---|---|---|
| P03-01 | Historical statement and period-aligned metrics pass independent expectations | G001–G007 pass exactly with declared tolerance; edge tests for missing/zero/negative denominators, mismatched periods/scope/currency; failed input blocks Ready |
| P03-02 | Chart/table/tooltip use same result, date/unit and missing status | Test compares chart dataset, table, tooltip text and export values for one selected revision; missing shown as gap/Missing; stale labelled after correction |
| P03-03 | Each implemented metric has contextual lesson and correct isolated exercises | Every registry entry has a Learn card; worked example equals engine output; practice cannot modify company facts; progress survives restart |
| P03-04 | First dossier PDF offline, evidence, status, snapshot stable after revisions | PDF generated under `unshare -rn`, opens with `QPdfDocument`; values/sources/model version present; old PDF SHA-256 unchanged after correction; no automatic recommendation |

## 11. Assumptions, risks and decisions

Assumptions:
- Synthetic fixtures only; no real DSE data.
- Annual corporate statements only in Level 03.
- Research tab remains PLANNED; the dossier is reached from Financials.
- Existing libraries are sufficient (section 1).

| Risk | Impact | Mitigation |
|---|---|---|
| Unmapped fixture aliases (net income, tax, FX cash) | ROE/margins show N/A | Mapping version 1.1 with tests |
| Metric definitions differ by textbook | Disputes about values | Registry shows definition; owner approves (D13) |
| QtCharts styling limits | Charts look inconsistent | Explicit colours, fonts, flat style; visual checks |
| Arabic text in PDF | Shaping/overflow | Use bundled IBM Plex Sans Arabic; render and inspect pages |
| Large PDFs / 4 GB RAM | Slow export | Vector drawing, bounded data; laptop test still Not run |
| Reports lost on restore | Broken evidence links | Include report files in backup manifest |

## 12. Decisions needing Yamen's approval

1. **Level 03 plan and Part B execution.** Recommended: approve as written.
2. **Metric definitions (D13).** Recommended: adopt the registry in section 3 (averages for ROE/ROA; quick ratio = cash + receivables; day count 365 only if cash-cycle days are added later).
3. **Negative denominator policy.** Recommended: zero denominator → N/A; negative denominator → Qualified, value shown with an explanation (not hidden, per mandate).
4. **Missing opening balance.** Recommended: N/A, never use closing balance as a proxy (G006).
5. **Academy storage.** Recommended: same workspace DB, separate `academy_progress` table, no company facts written.
6. **Dossier location.** Recommended: open the dossier from the Financials tab; keep the Research tab PLANNED until Level 09.
7. **Owner view label.** Recommended: default "No view"; only you can set Buy/Hold/Sell.
8. **Chart colours.** Recommended: mandate semantic green `#177653` / adverse `#B94B50` for charts; keep the existing theme status colours for UI pills.
9. **Dependencies.** Recommended: no new dependency (Qt Charts, QPdfWriter, openpyxl already available).
10. **Commits.** Recommended: local checkpoint commits allowed; no remote, no push until finished.

## 13. Not run (with reasons)

- Level 03 implementation and tests: not started; awaiting approval.
- Omarchy laptop check, Wayland, real 4 GB RAM limit: still Not run; no owner results received.
- Owner pilot with real local documents: optional, outside the repo, not run.
