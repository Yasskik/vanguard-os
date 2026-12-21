# VANGUARD OS — Level 05 Plan: Banking and Equity Valuation (Part A)

- **Status:** Proposed plan, awaiting owner approval. Nothing in Level 05 has been implemented.
- **Prepared:** 21 December 2026, about 17:25 (Damascus time, UTC+3).
- **Scope of this step:** Level 05 Part A only (preflight and read-only plan). Prompt: `prompts/05_Banking_and_Equity_Valuation.md`.
- **Acceptance IDs:** P05-01, P05-02, P05-03, P05-04.
- **Owner message (21 Dec 2026, 17:15 UTC+3):** "Proceed.", after reviewing Level 04. This plan treats Level 04 as **ACCEPTED by the owner**. The acceptance will be recorded in `CURRENT_STATE.md` and `docs/ACCEPTANCE_MATRIX.csv` when the Level 05 build (Part B) starts. The repo and kit were not modified during Part A.
- **Part B approval:** still needed. Approving this plan is separate from accepting Level 04.

## 0. Plain-language summary (read this first)

Levels 03 and 04 analysed a normal company (the demo manufacturer). A bank is different: its deposits are its funding, not trade debt, and its "product" is lending and financing. Level 05 adds a **bank workspace** that uses bank-specific measures, and a **bank valuation** that values the bank's equity directly.

1. **Bank data with original labels kept.** Bank figures (gross loans, allowances, deposits, earning assets, interest or financing income, impairment, regulatory capital, risk-weighted assets, non-performing loans) are stored as separate facts. The label exactly as the bank printed it is kept. Conventional banks and Islamic/participation banks are treated as explicit variants; an Islamic-finance label is only mapped to a conventional concept when there is mapping evidence. Insurance companies are not forced into the bank model.
2. **Bank ratios, each with its definition.** Net interest margin (NIM), ROA, ROE, cost-to-income, NPL ratio, coverage, loan-to-deposit, capital adequacy (CAR), funding mix and liquidity. Each shows its formula, dates, averaging and annualization. If an input is missing, the result is **N/A**: for example, missing risk-weighted assets gives N/A, never a CAR estimated from book equity.
3. **Bank workspace (Banking tab).** Capital and asset-quality strip, income trend, asset quality, funding structure, capital disclosure, evidence table and qualitative findings. Bank-only measures appear only for banks; for other companies the tab says why they are unavailable.
4. **Educational stress scenarios.** Base, Adverse and Favorable "what if" cases for impairment charges, margins/funding cost, deposit outflows and projected equity. One loss is never counted twice. If regulatory capital or a modelled RWA basis is missing, the regulatory capital ratio forecast is marked unsupported; a simple equity measure may be shown, clearly labelled as not a regulatory CAR.
5. **Bank valuation.** Dividend discount model (DDM) and residual income (RI) model, using cost of equity (not WACC). The corporate FCFF/DCF route is **blocked for banks by default**. P/B and P/E comparisons only when periods and definitions line up.
6. **Bank report and Academy.** An A4 bank report snapshot with source-linked evidence, strengths/risks and your own judgment, plus Learn cards for the bank measures and models.
7. **Demo.** Built and demonstrated on the synthetic DEMO-BANK fixture. A real DSE bank comes later, when you enter verified reports locally.

## 1. Prerequisite check

| Check | Evidence found | Result |
|---|---|---|
| Level 04 accepted | Owner "Proceed." on 21 Dec 2026 17:15 (UTC+3) after reviewing Level 04 | Treated as accepted; to be recorded at Part B start |
| Level 04 evidence | `evidence/level-04/EVIDENCE.md`, `HANDOFF-level-04.md` (REVIEW at handoff), 8 screenshots, 4-page sample valuation PDF | Present |
| Regression suite | `QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q` → **78 passed** (exit 0), re-run during Part A | Met |
| Lint / types | `ruff check src tests` clean; `mypy src` clean (59 files) | Met |
| Repo state | `git status` clean; HEAD `e9b1b82`; no remotes | Met |
| Kit integrity | `sha256sum -c MANIFEST.sha256` in `/workspace/vanguard-intake` → all OK; repo `fixtures/` identical to kit | Met |
| Registry and shared valuation infrastructure | Registry 1.1.0 with 16 entries (the FS and CORP families); `MetricResult` statuses; scenario/revision tables; `model_snapshot`; PDF snapshot writer | Present and reusable |
| Demo bank issuer | DEMO-BANK "Levant Sample Commercial Bank", `model_type = bank`, seeded in the demo workspace | Present, but **0 facts imported** |
| Golden fixtures | `fixtures/golden_cases.json`: G013 NPL, G014 coverage, G015 NIM, G016/G017 CAR, G018 DDM, G019 residual income | Present |
| Bank fixture | `fixtures/synthetic_bank_facts.csv`: 8 rows, FY2025, XTS | Present, partial (see gaps) |

**Findings from inspecting the current code (not blockers, but they shape the plan):**

- **The bank fixture cannot be imported as it is.** Staging `synthetic_bank_facts.csv` through the Data Desk importer returns `missing required columns: ['period_type', 'scope', 'basis', 'source_file', 'source_locator']`. The bank file has `source_note` instead of `source_file`/`source_locator`. The kit says fixtures are inputs to verify, not a final schema, so Part B will add a clearly labelled **demo bank loader** that reads the fixture unchanged and records each `source_note` as the fact's source note, with period type annual, scope as reported by the fixture note, and basis as-reported. The fixture file itself is not rewritten.
- **None of the 8 bank labels are in the taxonomy.** The starter taxonomy (`DEFAULT_TAXONOMY`) has corporate accounts only, so every bank label would arrive unmapped. Part B adds bank accounts (section 3).
- **Currency mismatch.** DEMO-BANK is seeded with reporting currency USD, while the bank fixture is in XTS. Part B will show the fixture's own currency (XTS) on every bank figure and will not convert; the issuer default currency will not override the fact currency.
- **The Valuation tab is not yet guarded by institution type.** Selecting DEMO-BANK on the Valuation tab tries the corporate forecast and fails with "No historical periods for forecast base year", shown as "Valuation unavailable: …". Nothing wrong is calculated, but the message is not a clear eligibility explanation. Part B replaces it with a bank valuation view and an explicit "corporate FCFF/DCF not eligible for banks by default" state.
- **Snapshots only allow two kinds.** `model_snapshot.kind` has `CHECK (kind IN ('forecast','valuation'))`. Bank stress and bank valuation snapshots need new kinds; see section 7 for the additive approach.

**Preflight libraries (checked by import in `.venv`):**

| Need | Available | Notes |
|---|---|---|
| Charts (income trend, funding bars, NPL/coverage, scenario comparison) | `PySide6.QtCharts` | Used since Level 00 |
| PDF bank report | `PySide6.QtGui.QPdfWriter` + `QPainter` | Same as Level 03 dossier and Level 04 snapshot |
| PDF checking | `PySide6.QtPdf.QPdfDocument` | Page count, text read-back, page rendering |
| XLSX / CSV | `openpyxl` 3.1.5 / standard library | Already approved |
| Math | Python `decimal` (28-digit context) | Pure domain, no float |

**Conclusion: no new dependency is needed.**

## 2. Scope

### In scope (Level 05)

- Bank taxonomy: conventional bank accounts plus explicit institution variants; raw labels preserved; mapping evidence recorded for any Islamic/participation label mapped to a conventional concept.
- Bank facts kept separate: gross loans/financing, allowances, net loans, cash/reserves, securities, other assets, customer deposits, wholesale/interbank funding, other liabilities, equity, interest/financing income and expense, fee income, operating expense, impairment charges, regulatory capital (reported CAR, Tier 1 or equivalent where disclosed), RWA, gross NPL, specific provisions, published liquidity ratios.
- Banking registry: NIM/financing margin, ROA, ROE, fee contribution, cost-to-income, NPL ratio, coverage, loan/deposit, CAR (eligible capital / RWA), reported CAR as disclosed, funding mix, liquidity disclosures; each with definition, dates, averaging, annualization, denominator rules and evidence.
- Bank workspace in the Banking tab: profile and variant, KPI strip, income trend, asset quality, funding structure, capital disclosure, evidence table, qualitative findings.
- Educational stress scenarios: impairment charge, margin/funding cost, fee and cost changes, deposit outflow, projected income, retained earnings and equity; capital-ratio projection only with eligible capital and modelled RWA.
- Bank DDM and residual income valuation with cost of equity; method eligibility by institution type; corporate FCFF route blocked for banks by default.
- P/B and P/E comparables only when periods, share class, currency and definitions align.
- Bank report template (A4 PDF snapshot) with source-linked evidence, strengths/risks and owner judgment; CSV/XLSX trace.
- Contextual Academy lessons for bank metrics and models.
- Schema v5, additive, with tested rollback; immutable bank snapshots.
- End-to-end demonstration on synthetic DEMO-BANK, including missing RWA/NPL variants created in disposable test workspaces.

### Out of scope (later levels or not planned)

- Credit analysis and DSCR (Level 06).
- Market data import, peer screens across many banks, FX/CPI series (Level 07). Full peer comparison with medians/percentiles is Level 07; Level 05 only does manual, dated P/B and P/E comparisons.
- Portfolio (Level 08); full Research workspace authoring (Level 09).
- Insurance company profiles and methods (mandate: separate profile and future method specification).
- Supervisory stress testing, regulatory capital calculations from risk weights, or any regulatory compliance claim.
- Quarterly or interim bank periods (annual only, as in Levels 03–04).
- Any live price feed, automatic Buy/Hold/Sell, or hardcoded prudential thresholds.

## 3. Banking data model and taxonomy

### 3.1 Institution variants

| Variant (`institution_variant`) | Meaning | Bank KPIs | Valuation methods |
|---|---|---|---|
| `conventional_bank` | Interest-based commercial bank | Eligible | DDM, RI; P/B, P/E if aligned |
| `islamic_participation_bank` | Islamic or participation bank with its own financing and income labels | Eligible only for mapped concepts with mapping evidence; otherwise N/A with reason | DDM, RI if inputs comparable |
| `insurance` | Insurance company | Not eligible: "Insurance needs a separate profile (not in Level 05)" | None in Level 05 |
| `corporate` / `holding` | Non-bank | Not eligible | Corporate DCF (Level 04) |

- DEMO-BANK is `conventional_bank`. The variant is stored per issuer in the new `bank_profile` table; existing `model_type` values are not rewritten.
- **Raw labels preserved:** every fact keeps `raw_label` as imported. Mapping never overwrites it.

### 3.2 Proposed bank accounts (taxonomy 1.2, added as data rows, no schema change)

| Group | Account IDs |
|---|---|
| Assets | `bank_cash_reserves`, `bank_securities`, `gross_loans`, `loan_allowances`, `net_loans`, `bank_other_assets`, `bank_total_assets`, `average_earning_assets`, `average_total_assets` |
| Funding and equity | `customer_deposits`, `wholesale_interbank_funding`, `bank_other_liabilities`, `bank_total_equity`, `common_equity`, `average_common_equity` |
| Income | `interest_income`, `interest_expense_bank`, `net_interest_income`, `financing_income`, `financing_expense`, `net_financing_income`, `fee_income`, `bank_operating_income`, `bank_operating_expense`, `impairment_charge`, `bank_net_income`, `net_income_common` |
| Asset quality | `gross_npl`, `specific_provisions_against_npl`, `stage_balances` (if disclosed) |
| Regulatory and liquidity | `eligible_regulatory_capital`, `tier1_capital`, `risk_weighted_assets`, `reported_car`, `published_liquidity_ratio` |
| Distributions | `dividends_common`, `dividends_per_share`, `shares_outstanding` (existing) |

- Gross loans, allowances and net loans are **separate facts**. Net loans are never used as a proxy for gross loans in the NPL ratio.
- Regulatory capital, RWA, NPL and liquidity ratios are source-linked facts, never derived from ordinary equity.
- **Islamic/participation mapping:** labels such as "net financing income" map to the financing-margin numerator only when a mapping record exists (source note, definition, author). Without evidence the conventional metric shows N/A "no mapping evidence"; the raw label stays visible. No equivalence is implied.

### 3.3 Availability states

Each bank metric is shown as one of: value with status (Ready / Qualified), **N/A** with reason (missing input, not disclosed, no mapping evidence, not eligible), or **Blocked** (scope, date, currency or denominator mismatch). A reported zero is shown as 0. Missing is never shown as zero.

## 4. Banking metric registry (registry 1.2.0)

All formulas use `Decimal`. Results carry metric ID, version, operands with fact IDs, period, status, warnings and definition text. Display rounding never changes stored values.

| ID | Formula (default definition) | Averaging / annualization | Missing or invalid |
|---|---|---|---|
| `BANK.NIM` | Net interest income (annual) / average earning assets | Annual period; interim periods annualized only if the period length is known and disclosed, otherwise Qualified. Average earning assets: issuer-disclosed average if given; else simple average of opening and closing earning assets when both are comparable; else N/A | Missing numerator or average → N/A. For the financing-margin variant the numerator is net financing income, only with mapping evidence |
| `BANK.ROA` | Net income / average total assets | Same averaging rule as NIM | No comparable average and no disclosed average → N/A (no ending-balance proxy, as in G006) |
| `BANK.ROE` | Net income attributable to common equity / average common equity | Same averaging rule | Zero or negative average equity → N/A with reason; missing opening equity → N/A |
| `BANK.FEE_CONTRIBUTION` | Fee income / operating income | Same period | Missing or zero operating income → N/A |
| `BANK.COST_INCOME` | Operating expenses / operating income (definition shown; issuer definition takes precedence if recorded) | Same period | Zero or missing operating income → N/A |
| `BANK.NPL` | Gross NPL / gross comparable loans | Same date, same scope | Missing NPL → N/A; net-loan denominator or date mismatch → Blocked |
| `BANK.COVERAGE` | Specific provisions against NPL / gross NPL (definition shown; total-allowance variant only if labelled as such) | Same date | Gross NPL zero → N/A; missing → N/A |
| `BANK.LOAN_DEPOSIT` | Gross loans / customer deposits (net-loan variant only if labelled) | Same date | Missing deposits → N/A; zero deposits → N/A |
| `BANK.CAR` | Eligible regulatory capital / risk-weighted assets | Same date | Missing RWA or eligible capital → N/A (G017); book equity is never substituted |
| `BANK.CAR_REPORTED` | Reported CAR as disclosed, kept with its original definition and scope | As disclosed | Not disclosed → N/A; compared with computed CAR only when definitions match |
| `BANK.FUNDING_MIX` | Each funding source / total funding (customer deposits, wholesale/interbank, other) | Same date | Missing component → that share N/A; no plug to make shares sum to 100% |
| `BANK.LIQUIDITY` | Published liquidity ratio as disclosed, with original definition | As disclosed | Not disclosed → N/A |
| `BANK.TIER1` | Tier 1 capital / RWA, only where disclosed | Same date | Missing → N/A |

- **No thresholds.** No capital, liquidity or NPL threshold is hardcoded. A comparison against a requirement is shown only if you enter a documented applicable requirement with its source and date.
- **Dates and evidence.** Every ratio shows the period end, scope, basis, definition and source locator in the inspector.

### 4.1 Golden values from the fixtures (independently checked)

| Case | Inputs (DEMO-BANK FY2025, XTS) | Expected |
|---|---|---|
| G013 NPL | gross NPL 40, gross loans 800 | 0.05 (5.00%) Ready |
| G014 Coverage | specific provisions 30, gross NPL 40 | 0.75 (75.00%) Ready |
| G015 NIM | net interest income 50, average earning assets 1000 | 0.05 (5.00%) Ready, annual |
| G016 CAR | eligible regulatory capital 150, RWA 1000 | 0.15 (15.00%) Ready |
| G017 CAR | book equity 150, RWA missing | N/A; no book proxy |
| Loan/deposit (derived) | gross loans 800, customer deposits 700 | 800 / 700 = 1.142857… (114.29%) |
| ROA, ROE, cost-to-income | net income, total assets, equity, operating expenses not in fixture | N/A (not disclosed) |

Missing-field tests use disposable copies of the fixture with RWA or NPL removed; the supplied fixture is not edited.

## 5. Educational stress scenarios

- **Cases:** Base, Adverse, Favorable, Custom, reusing the Level 04 `scenario` / `scenario_revision` / `assumption` tables with bank assumption keys. Each assumption stores value, unit, basis, source or rationale and author.
- **Inputs:** dated base disclosures; projected loan growth; change in margin or yield and funding cost (in percentage points or basis points, stored distinctly); fee income change; operating cost change; impairment charge (amount or rate on loans); deposit outflow rate; optional documented capital actions (for example a capital injection, with reason).
- **Separation of stocks and flows:** reported NPL balances and allowance stock are kept apart from impairment expense. An NPL roll-forward (opening NPL + new NPL − write-offs − cures) is done only when the data exist; otherwise it is marked "not modeled".
- **Model (one projected year by default, horizon selectable):**
  - Net interest income = base net interest income × (1 + loan growth) + margin change effect on average earning assets, as explicitly assumed.
  - Pre-tax profit = net interest income + fee income − operating expense − impairment charge.
  - Tax = max(pre-tax profit, 0) × tax rate; the tax rate is an explicit assumption (not in the fixture).
  - Net income → dividends (explicit amount or payout) → retained earnings → closing equity = opening equity + net income − dividends ± explicit capital actions.
  - Deposit outflow = opening deposits × outflow rate; closing deposits shown; funding gap shown only against explicitly stated liquidity sources.
- **No double counting:** the impairment charge hits profit once and equity once through retained earnings. Allowance stock changes are not deducted again. A test checks that equity falls by exactly the after-tax impairment effect.
- **Capital ratio projection:** only if eligible regulatory capital and a modelled RWA basis exist. Otherwise the regulatory CAR forecast is marked **unsupported**; an equity-to-assets or equity measure may be shown labelled "Equity proxy — not a regulatory CAR". With the supplied fixture, RWA exists at the base date but no modelled RWA basis for forecast years, so the projection is unsupported unless you supply one.
- **Label:** "Educational scenario — not a supervisory stress test." Incomplete channels (for example FX losses, fee shock not modelled) are listed as "not modeled".
- **Reconciliation:** income, retained earnings and equity reconcile in every case; exports reproduce the case exactly.

### 5.1 Hand-calculated stress example (proposed, independently computed)

Labelled synthetic educational assumptions, not fixture facts: opening equity 150 (set equal to eligible regulatory capital 150 only for this illustration, and labelled as an assumption), fee income 10, operating expense 25, base impairment 10, tax rate 20%, payout 40%, loan growth 0.

| Line | Base | Adverse | Favorable |
|---|---|---|---|
| Assumption | NIM unchanged; impairment 10; outflow 0 | Net interest income −4%; impairment +16 (total 26); outflow 10% | Net interest income +2%; impairment 8 |
| Net interest income | 50 | 48 | 51 |
| Pre-tax profit | 25 | 7 | 28 |
| Tax | 5 | 1.4 | 5.6 |
| Net income | 20 | 5.6 | 22.4 |
| Dividends | 8 | 2.24 | 8.96 |
| Closing equity | 162 | 153.36 | 163.44 |
| ROE (average equity) | 12.82% | 3.69% | 14.29% |
| Deposits closing (from 700) | 700 | 630 | 700 |
| Regulatory CAR forecast | Unsupported (no modelled RWA) | Unsupported | Unsupported |

## 6. Bank valuation: DDM and residual income

### 6.1 Method eligibility

- For `bank` issuers the Valuation tab opens the **bank valuation** view: DDM, residual income, and aligned P/B and P/E.
- Corporate FCFF/DCF is **blocked for banks by default**, with the message "Corporate FCFF/DCF is not eligible for banks by default (mandate section 15)". An educational override is possible only with a recorded reason, and the result is then labelled "Educational / Qualified — corporate method applied to a bank".
- Corporate issuers keep the Level 04 DCF view unchanged.
- Discount rate is always labelled **cost of equity (Ke)**, never WACC. Ke is entered by you with source, currency, nominal/real basis and date; no computed or guessed Ke.

### 6.2 Dividend discount model

- Inputs: dated, sourced dividend history; forecast dividends per share (from earnings, payout policy, capital needs and sustainable growth); Ke; terminal growth g.
- Multi-stage: value = Σ DPS_t / (1 + Ke)^t + PV of terminal value; terminal value at end of year n = DPS_n × (1 + g) / (Ke − g), only if Ke > g.
- Constant-growth form (G018): value = DPS_1 / (Ke − g) = 5 / 0.06 = 83.333333… per share.
- Ke ≤ g → Blocked. Ke ≤ −1 or missing → Blocked. No dividend history or irregular dividends → method limitation shown; alternatives (RI, P/B) offered; payments are never invented.
- Capital needs: if the payout implied by forecast dividends would breach a capital assumption you entered, a warning is shown; no automatic change to dividends.

### 6.3 Residual income model

- Value = beginning common book equity + Σ RI_t / (1 + Ke)^t + PV of terminal RI, where RI_t = net income to common_t − Ke × beginning common equity_t.
- Book equity roll-forward: closing = opening + net income − dividends ± other equity changes (OCI, issuance, buybacks), each recorded.
- **Clean-surplus exceptions:** OCI or direct equity changes are listed; if they are material and not modelled, the result is Qualified with the exception named.
- Share counts reconciled between book equity, per-share values and dividends; mismatch → Qualified or Blocked.
- Terminal RI requires an explicit fade or stability assumption; G019 uses terminal RI = 0, explicitly assumed.
- Negative or zero beginning book equity → RI per share N/A or Qualified with reason; negative equity is shown, never hidden.

G019 check: opening 100; RI_1 = 15 − 10% × 100 = 5; closing 110; RI_2 = 16.5 − 10% × 110 = 5.5; closing 120; value = 100 + 5 / 1.1 + 5.5 / 1.21 = 109.090909…

### 6.4 Hand-calculated multi-year DDM example (proposed)

Synthetic: DPS 5.00, 5.30, 5.60; Ke 12%; g 4%. PV of dividends = 4.464286 + 4.225128 + 3.985969 = 12.675383. Terminal value at end of year 3 = 5.60 × 1.04 / 0.08 = 72.80; PV = 51.817602. Value = **64.492985** per share.

### 6.5 Market comparisons and synthesis

- P/B = dated price / book value per common share; P/E = dated price / earnings per common share. Only when period, share class, currency and definitions align. Negative earnings → P/E N/A. Non-comparable periods → flagged "not comparable".
- Low P/B is never described as "cheap"; profitability, asset quality and capital context are shown beside multiples.
- Method results are shown side by side with their assumptions. No automatic averaging; you may record your own weighting and reason. No Buy/Hold/Sell.
- Price reference: manual, dated; missing → N/A; older than 90 days before the valuation date → Qualified (same rule as Level 04).

## 7. Data model and migration

Proposed **schema v5** (`0005_banking.sql`), additive only:

| Table | Purpose |
|---|---|
| `bank_profile` | issuer, institution variant, mapping-evidence note, author, updated_at |
| `bank_mapping_evidence` | raw label, mapped account, evidence source, definition, author, created_at (Islamic/participation mappings) |
| `bank_stress_run` | scenario revision, status, input hash, model version, base fact revision IDs, result JSON, warnings, stale flag, capital-projection status |
| `bank_valuation_input` | issuer, method (DDM/RI), Ke + source/currency/basis/date, g, dividend forecasts JSON, RI inputs JSON, terminal assumption, shares + date, price + date, override reason |
| `bank_valuation_run` | valuation input, status, input hash, result JSON, stale flag |
| `bank_peer_input` | manual dated peer P/B and P/E inputs with period, share class, definition and inclusion reason |
| `bank_snapshot` | immutable snapshot of a bank profile/stress/valuation run, with kind, assumptions, dates, PDF/CSV/XLSX paths and SHA-256 |

- New bank accounts are inserted as taxonomy rows with `INSERT OR IGNORE` (data, not schema).
- `model_snapshot` is left unchanged; bank snapshots use the new `bank_snapshot` table, which avoids rebuilding a table with a CHECK constraint.
- **Migration:** existing runner, which takes a pre-migration snapshot (`*.pre-migrate`) and restores it on failure.
- **Rollback plan:** restore the pre-migration snapshot (schema v4). Tested by migrating v4 → v5, checking new tables and existing Level 04 data, then restoring and confirming v4 is intact. Forced failure at v5 must leave v4 usable.
- Backup/restore already covers `reports/`; bank reports are stored there.

## 8. Affected files (proposed)

- New: `src/vanguard/domain/engine/banking.py` (metrics, availability), `domain/engine/bank_stress.py`, `domain/engine/bank_valuation.py` (DDM, RI, P/B, P/E, eligibility); bank registry entries in `domain/engine/registry.py` (1.2.0); bank accounts in `domain/facts.py`.
- New: `infrastructure/migrations/0005_banking.sql`, `repositories/bank_repo.py`, `infrastructure/bank_pdf.py`.
- New: `application/banking.py`, `application/bank_stress.py`, `application/bank_valuation.py`; demo bank loader for the fixture.
- New: `presentation/banking.py` (Banking tab with profile, stress and findings sub-views).
- Changed: `presentation/shell.py` (Banking tab live), `presentation/valuation.py` (bank view and eligibility guard), `application/workspaces.py` (demo bank data), `infrastructure/export.py`, version bump to `0.5.0`.
- Tests: `tests/unit/test_level05_bank_metrics.py`, `tests/unit/test_level05_stress_valuation.py`, `tests/integration/test_level05_banking.py`, `tests/integration/test_level05_bank_pdf_layout.py`, `tests/e2e/test_level05_ui.py`; update tab-state and schema-version assertions.

## 9. UI design (approved Private Bank look)

- **Look:** ivory `#FBF8F1` background, white surfaces, burgundy `#781D35` headings and selection, brass `#C9A24D` rules, green `#177653` and adverse `#B94B50` with text cues, Libre Baskerville headings, Inter data, tabular digits. No gradients, no shadows, no 3D, no interpolation of missing records. Text sized for older readers; warnings always carry text, never colour alone.
- **Banking tab (live):** issuer and variant selector at top; KPI strip (NIM, ROE, NPL, coverage, loan/deposit, CAR) with status and "N/A — reason" labels; sub-views **Profile**, **Stress**, **Findings**.
- **Profile:** income trend line chart; asset-quality panel (NPL and coverage); funding structure bars (customer deposits, wholesale/interbank, other; missing parts shown as N/A, not filled); capital disclosure table (eligible capital, RWA, computed CAR, reported CAR with definitions); evidence table with raw label, mapped account, value, unit, period and source note.
- **Stress:** case selector (Base / Adverse / Favorable / Custom), assumption editor with provenance, projected income and equity table, scenario comparison bars, capital-projection status ("Unsupported — no modelled RWA"), list of channels "not modeled".
- **Findings:** qualitative prompts from mandate section 13 (recurring income drivers, earnings quality, funding concentration, FX and credit exposure, missing evidence, what would change the thesis) with your own notes; strengths and risks recorded by you.
- **Non-bank issuers:** Banking tab shows "Bank measures are only available for banks" with the issuer's model type.
- **Valuation tab for banks:** method selector (DDM, Residual income, P/B, P/E), Ke input with source, dividend or RI inputs, results per share, roll-forward table, corporate FCFF shown as blocked with reason, side-by-side method comparison.
- **Inspector:** selected value shows formula, version, definition, operands with fact IDs, raw label, source note, averaging and annualization, status and warnings, plus Learn.
- **Narrow windows:** checked at 1024 px wide; buttons and labels must not clip (lesson from Level 04 review).
- **Honest states:** empty ("No bank data imported"), partial fixture ("Partial bank fixture — not full statements"), N/A, blocked, stale, demo (SAMPLE MODE).

## 10. Bank report and Academy

- **Bank report (A4 PDF snapshot):** cover (bank, variant, period, currency, as-of, status, SAMPLE MODE for demo); bank profile and KPI table with definitions; asset quality, funding and capital sections; stress comparison; valuation methods with assumptions and Ke label; strengths/risks and owner judgment; sources with raw labels; limitations; model and registry versions; page numbers.
- Companion CSV/XLSX trace of inputs and results. Snapshot immutable; later corrections do not change it.
- Every PDF page is rendered to PNG and inspected visually (the Level 04 squashed-PDF problem must not recur); a layout test checks text positions.
- **Academy:** Learn cards for NIM, ROA/ROE for banks, cost-to-income, NPL, coverage, loan/deposit, CAR (and why book equity is not regulatory capital), stress scenarios (educational, no double count), DDM, residual income, and why banks are not valued with corporate FCFF. Exercises use the synthetic golden values; progress stays isolated.

## 11. Part B implementation sequence (after approval)

1. Record Level 04 as ACCEPTED in `CURRENT_STATE.md` and `docs/ACCEPTANCE_MATRIX.csv` (`P04-01`..`P04-04`), keeping laptop checks Not run.
2. Schema v5 migration with snapshot and rollback test; bank repository; bank taxonomy rows.
3. Demo bank loader that reads the bank fixture unchanged, preserving source notes and currency.
4. Banking metrics engine and registry 1.2.0; G013–G017 and missing/denominator/scope tests.
5. Stress engine; hand-calculated stress fixture; double-count and unsupported-CAR tests.
6. Bank valuation engine: DDM, RI, eligibility, P/B and P/E alignment; G018, G019 and edge tests.
7. Application services: runs with hashes, stale invalidation, snapshots, exports.
8. Banking tab UI and bank valuation view in the Private Bank look.
9. Bank report PDF, CSV/XLSX trace, Academy lessons.
10. End-to-end test: load bank fixture → metrics → stress → valuation → edit assumption (stale) → snapshot unchanged → backup → restore; missing RWA/NPL; bank FCFF blocked.
11. Full regression, lint, format, type check, install, offline launch; screenshots and PDF pages inspected visually; evidence and handoff (status REVIEW).

## 12. Proposed commands

```bash
cd /workspace/vanguard-os
QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q tests/unit/test_level05_bank_metrics.py tests/unit/test_level05_stress_valuation.py
QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q            # full regression (Levels 01-05)
.venv/bin/ruff check src tests
.venv/bin/ruff format --check src tests
.venv/bin/mypy src
bash packaging/install.sh --prefix /tmp/vg-l05-prefix
unshare -rn env QT_QPA_PLATFORM=offscreen VANGUARD_DATA_DIR=/tmp/vg-l05 /tmp/vg-l05-prefix/bin/vanguard-os diagnose --workspace demo
unshare -rn env QT_QPA_PLATFORM=offscreen VANGUARD_DATA_DIR=/tmp/vg-l05 timeout 4 /tmp/vg-l05-prefix/bin/vanguard-os
(cd /workspace/vanguard-intake && sha256sum -c MANIFEST.sha256 --quiet)
```

**Manual demo (owner):** open Demo workspace → DEMO-BANK → Banking → Profile → see NPL 5.00%, coverage 75.00%, NIM 5.00%, CAR 15.00%, loan/deposit 114.29%, and ROA/ROE/cost-to-income as N/A → remove RWA in a copy → CAR shows N/A → Stress → run Base/Adverse/Favorable → see equity 162 / 153.36 / 163.44 and "CAR forecast unsupported" → Valuation → bank view → DDM 83.33 (G018) and RI 109.09 (G019) → corporate FCFF shown blocked → save bank report PDF → Learn card for CAR.

## 13. Acceptance criteria mapped to P05

| ID | Requirement | Measurable check |
|---|---|---|
| P05-01 | Bank account profile and unsupported metric availability explicit | Bank fixture loads with raw labels and source notes; missing RWA → CAR N/A; missing NPL → NPL and coverage N/A; bank-only KPIs hidden or marked not eligible for non-banks; insurance shows separate-profile message; Islamic label without mapping evidence → N/A with reason; source trace visible in inspector |
| P05-02 | Bank ratios definitions, dates and values verified | G013–G017 match within 0.000001 with expected status; loan/deposit = 1.142857; net-loan denominator for NPL → Blocked; date or scope mismatch → Blocked; missing average → ROA/ROE N/A; no hardcoded thresholds |
| P05-03 | Stress projection coherent, no double loss or fake regulatory CAR | Hand-calculated Base/Adverse/Favorable match; income, retained earnings and equity reconcile; impairment affects equity once; deposit outflow shown; missing eligible capital or modelled RWA → CAR forecast unsupported, equity proxy labelled not regulatory; exports reproduce case |
| P05-04 | DDM/residual income and bank method eligibility verified | G018 = 83.333333 and G019 = 109.090909 within 0.000001; Ke ≤ g → Blocked; no dividend history → limitation shown; negative book equity handled; RI roll-forward reconciles; clean-surplus exception flagged; bank FCFF blocked by default; P/B or P/E on non-comparable periods flagged; Ke labelled distinctly from WACC; snapshots unchanged after edits |

## 14. Fixture gaps

- The bank fixture is a partial metric fixture: 8 rows for one year (FY2025). It has no income statement beyond net interest income, no total assets, equity, operating income or expenses, no opening balances, no dividend history, no share count, no price, and only one period, so no trends.
- It lacks the importer's required columns (`period_type`, `scope`, `basis`, `source_file`, `source_locator`); it uses `source_note`.
- Bank labels are not in the taxonomy; DEMO-BANK has 0 imported facts.
- Currency XTS in the fixture versus USD as DEMO-BANK's reporting currency.
- No golden stress fixture, no multi-period DDM fixture beyond G018, no Islamic/participation fixture, no peer data.
- Consequence: ROA, ROE, cost-to-income, fee contribution, funding mix, trends and per-share values are N/A on the supplied fixture. Stress and valuation demos use clearly labelled synthetic educational assumptions entered in the demo, never presented as reported facts.

## 15. Assumptions and risks

| Assumption / risk | Mitigation |
|---|---|
| Partial fixture could tempt filling gaps | Missing stays N/A; demo assumptions labelled synthetic and educational |
| Bank fixture format differs from importer | Dedicated demo loader; fixture file unchanged; real reports still go through Data Desk mapping |
| Islamic/participation labels treated as equivalent | Mapping only with recorded evidence; otherwise N/A |
| Regulatory CAR confused with equity measures | Separate IDs; equity proxy labelled "not a regulatory CAR"; no thresholds |
| Double-counted impairment in stress | Stock/flow separation; reconciliation test |
| Corporate DCF silently applied to banks | Eligibility guard by model type; override only educational with reason |
| Ke confused with WACC | Labels and inspector show "cost of equity (Ke)" |
| Snapshot PDF layout regression | Render pages to PNG and inspect; layout test |
| Narrow window clipping | 1024 px screenshots inspected |
| 4 GB RAM laptop, Omarchy/Wayland | Still Not run; bounded data |

## 16. Decisions needing Yamen's approval

1. **Level 05 plan and Part B execution.** Recommended: approve as written.
2. **Bank fixture loading.** Recommended: a labelled demo bank loader reads the fixture unchanged and keeps `source_note`; the fixture file is not rewritten; real bank reports use the normal Data Desk import with mapping.
3. **Institution variants.** Recommended: store variant per issuer (conventional bank, Islamic/participation bank, insurance, corporate); DEMO-BANK = conventional bank; insurance shows "separate profile, not in Level 05".
4. **Islamic/participation mapping.** Recommended: map only with recorded mapping evidence; otherwise N/A "no mapping evidence"; raw labels always shown.
5. **Averages.** Recommended: use issuer-disclosed averages when given (as in the NIM fixture); otherwise simple opening/closing average when comparable; otherwise N/A, no ending-balance proxy.
6. **Annualization.** Recommended: annual periods as reported; interim periods annualized only when period length is known, otherwise Qualified.
7. **Coverage definition.** Recommended: specific provisions against NPL / gross NPL (as in G014), with definition shown; total-allowance coverage only if labelled.
8. **Loan/deposit definition.** Recommended: gross loans / customer deposits, definition shown.
9. **Capital thresholds.** Recommended: none hardcoded; compare only with a documented requirement you enter with source and date.
10. **Stress defaults.** Recommended: one projected year by default, Base/Adverse/Favorable cases, tax rate and payout as explicit assumptions, impairment through profit only once, CAR forecast unsupported without eligible capital and modelled RWA.
11. **Stress illustration values.** Recommended: use the labelled synthetic assumptions in section 5.1 for the demo.
12. **Cost of equity.** Recommended: entered by you with source, currency, basis and date; no computed Ke.
13. **Corporate FCFF for banks.** Recommended: blocked by default; educational override only with a recorded reason, labelled Educational / Qualified.
14. **DDM and RI terminal assumptions.** Recommended: DDM Gordon terminal only if Ke > g; RI terminal requires explicit fade or zero-RI assumption, shown.
15. **P/B and P/E comparables.** Recommended: manual dated inputs; shown only when period, share class, currency and definitions align.
16. **Price reference.** Recommended: manual dated price; missing → N/A; older than 90 days → Qualified; no Buy/Hold/Sell.
17. **Bank report.** Recommended: A4 PDF snapshot plus CSV/XLSX trace in `reports/`.
18. **Currency display.** Recommended: show each fact's own currency (XTS for the fixture); no conversion.
19. **Dependencies.** Recommended: no new dependency.
20. **Commits.** Recommended: local checkpoint commits allowed; no remote, no push until finished.

## 17. Not run (with reasons)

- Level 05 implementation and tests: not started; awaiting approval.
- Omarchy laptop check, Wayland, real 4 GB RAM limit: still Not run; no owner results received.
- Owner pilot with a real DSE bank report: later, entered locally by the owner, outside the repo.
