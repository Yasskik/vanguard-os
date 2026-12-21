# VANGUARD OS — Level 06 Plan: Credit Analysis (Part A)

- **Status:** APPROVED by owner at 18:09 UTC+3 on 21 Dec 2026 (all 19 recommended defaults). Part B implemented and gap-fill complete (charts, editors, metrics, XLSX, Favorable/Custom, verdict, DSCR 2dp, Learn); schema v7; level left in REVIEW.
- **Prepared:** 21 December 2026, about 18:30 (Damascus time, UTC+3).
- **Scope of this step:** Level 06 Part A only (preflight and read-only plan). Prompt: `prompts/06_Credit_Analysis.md`.
- **Acceptance IDs:** P06-01, P06-02, P06-03.
- **Owner message (21 Dec 2026, 18:03 UTC+3):** "Proceed", after being told that "Proceed" would mark Level 05 accepted and start the Level 06 plan. This plan treats Level 05 as **ACCEPTED by the owner**. The acceptance is recorded locally in commit `f9dde14` (`CURRENT_STATE.md`, `docs/ACCEPTANCE_MATRIX.csv` P05-01..P05-04, and the status table in `README.md`). Nothing was pushed.
- **Part B approval:** still needed. Approving this plan is separate from accepting Level 05.
- **Target platform:** Omarchy (Arch Linux) on Yamen's laptop (Intel i3 7th gen, 4 GB RAM, SSD), Wayland. Built on the Debian 13 box.

## 0. Plain-language summary (read this first)

Levels 03–05 asked "what is this company or bank worth?". Level 06 asks a different question: **can a borrower repay a loan?** It adds a **Credit tab** (today it is a disabled "Credit (Planned)" tab) that works like a careful credit analyst's notebook.

1. **Borrower dossier.** Who the borrower is, why the loan is needed, and a clear label: **Hypothetical** (a loan we are imagining) or **Actual** (a real loan that exists). Loan terms: amount, currency, draw date, tenor, interest rate and how it is set, how the loan is repaid, how often, fees, any large final payment (balloon), collateral notes, seniority and covenants.
2. **Loan schedule.** A period-by-period table: opening balance, interest, principal paid, fees, total payment, closing balance. It supports zero interest, equal principal, equal instalments (annuity), interest-only and balloon loans. The balance can never go negative and must end at exactly zero.
3. **CFADS and DSCR.** CFADS = cash flow available for debt service. DSCR = CFADS ÷ scheduled debt service for the **same** period. The app always shows **two** DSCRs side by side: **unadjusted** and **adjusted**. Any adjustment (add-back) needs a source, a reason and whether it recurs. If the periods do not match, DSCR is **Blocked** (G021). If debt service is zero, DSCR is **N/A**.
4. **Refinancing only when entered.** A refinance is a separate, explicit scenario. The app never assumes one.
5. **Scenarios.** Base and Adverse (plus Favorable/Custom). An Adverse case may keep debt service fixed only for a fixed-rate loan with no refinance, and it must say why. A variable rate or a refinance needs its own modelled schedule.
6. **Borrower credit metrics and charts.** Liquidity, leverage, interest cover, working capital and cash generation from the existing Level 03 engine; charts for the loan balance, debt maturities by year, DSCR over time and cash runway.
7. **Covenant flags only for thresholds you enter.** A covenant is checked only against a threshold you typed in with its source (for example the loan agreement). Nothing is hardcoded. There is **no** automatic approve/decline and **no** probability of default.
8. **Credit memo PDF and Academy.** An A4 credit memo snapshot with sources, scenario, limitations and your own verdict, carrying the hypothetical label on every page and every export. Learn cards explain amortization, CFADS, DSCR, adjustments, refinancing and covenants.

**Demo.** Built on the synthetic DEMO-CORP ("Cedar Sample Manufacturing") as the borrower, with a clearly labelled **hypothetical** loan, because the kit has no credit fixture (see section 14).

## 1. Prerequisite check

| Check | Evidence found | Result |
|---|---|---|
| Level 05 accepted | Owner "Proceed" on 21 Dec 2026 18:03 (UTC+3) | Accepted; recorded in local commit `f9dde14` |
| Level 05 evidence | `evidence/level-05/EVIDENCE.md`, `HANDOFF-level-05.md` (REVIEW at handoff), 11 screenshots, 4-page bank report PDF, PDF page renders | Present |
| Regression suite | `QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q` → **115 passed** (exit 0), re-run during Part A | Met |
| Lint / format / types | `ruff check` clean; `ruff format --check` 98 files formatted; `mypy src` 69 files, no issues | Met |
| Repo state | `git status` clean; HEAD `f9dde14` on `main`; `origin` = public GitHub `Yasskik/vanguard-os` at `80e0dde` before this local commit | Met; nothing pushed |
| Kit integrity | `sha256sum -c MANIFEST.sha256` in `/workspace/vanguard-intake` → all OK; repo `fixtures/` identical to kit | Met |
| Schema | Schema **v5**; migrations `0001`–`0005`; runner takes a `*.pre-migrate` snapshot before migrating | Present |
| Forecast and source rules | Level 04 `scenario` / `scenario_revision` / `assumption` tables, `forecast_run` with input hash and stale flag; Level 03 facts with provenance | Present and reusable |
| Golden fixtures | `fixtures/golden_cases.json`: G020 DSCR 1.2, G021 DSCR period mismatch Blocked, G022 zero-rate equal principal 250, G023 equal principal with interest [600, 550] | Present |
| Credit fixture | **None.** No borrower, loan terms, CFADS or debt schedule fixture exists in the kit | Gap (section 14) |

**Findings from inspecting the current code (not blockers, but they shape the plan):**

- **The Credit tab is already reserved but disabled.** `presentation/shell.py` lists `("Credit", False)`, so it shows "Credit (Planned)". Part B turns it on.
- **No credit code exists.** A search of `src/` finds no loan schedule, CFADS or DSCR logic. The only "credit" hits are bank allowance labels.
- **The Level 04 forecast can feed projected CFADS.** `domain/engine/forecast.py` gives, per year, net income, depreciation, change in working capital, CFO, capex, interest and cash. It records its input hash and becomes stale when history or assumptions change. Credit runs that use a forecast will store the forecast run ID and inherit its stale state.
- **Forecast CFO is after interest.** In the forecast, CFO = net income + depreciation − ΔNWC, and net income is after interest. So interest must be added back to reach "cash available for debt service".
- **Existing DEMO-CORP debt has no repayment schedule.** The fixture has non-current debt 200 (2024) and 230 (2025) and interest 15 and 20, but no principal repayment dates. So the debt service of existing debt is **missing**, not zero (section 6).
- **DEMO-CORP facts are in XTS**, while its issuer default currency is USD. As in Levels 04–05, the app will show each fact's own currency (XTS) and never convert.
- **PDF lesson from Level 04.** Qt's `QPdfWriter` defaults to 1200 dpi and squashes text. `valuation_pdf.py` and `bank_pdf.py` call `writer.setResolution(150)`. The credit memo must do the same.
- **Version numbers now:** app 0.5.0, schema v5, registry 1.2.0.

**Preflight libraries (already installed in `.venv`):**

| Need | Available | Notes |
|---|---|---|
| Charts (balance, maturities, DSCR path, cash) | `PySide6.QtCharts` | Used since Level 00 |
| Credit memo PDF | `PySide6.QtGui.QPdfWriter` + `QPainter` | Same as dossier, valuation and bank reports |
| PDF checking | `PySide6.QtPdf.QPdfDocument` and `pdftoppm` | Page count, text read-back, page rendering |
| CSV / XLSX | standard library / `openpyxl` 3.1.5 | Already approved |
| Dates | standard library `datetime` | Payment dates by frequency |
| Math | Python `decimal` (28-digit context) | Pure domain, no float |

**Conclusion: no new dependency is needed.** Computing a fractional power such as (1 + r)^n is done with Decimal multiplication for whole-number n, so no float is involved.

## 2. Scope

### In scope (Level 06)

- Borrower dossier: profile, purpose, **Hypothetical / Actual** label, currency, and loan terms (principal, draw date, tenor, rate type and basis, amortization type, instalment frequency, fees, balloon, grace, collateral notes, seniority, covenant definitions), each with source or rationale.
- Loan schedule engine: opening balance, interest, principal, fees, total debt service, closing balance, payment dates; zero rate, equal principal, annuity, interest-only, balloon, grace periods and irregular final payment.
- Explicit refinance scenario, only when entered.
- CFADS definition (shown), from historical facts or a linked Level 04 forecast scenario; unadjusted and adjusted CFADS side by side; adjustments with source, rationale and recurrence.
- DSCR per analysis period, with period alignment checks and zero-denominator handling.
- Base / Adverse / Favorable / Custom credit scenarios with provenance; fixed-debt-service note for Adverse; variable-rate and refinance schedules.
- Borrower credit metrics reused from Level 03 (liquidity, leverage, interest cover, working capital, cash generation) plus debt maturity view.
- Charts: loan balance over time, debt maturities by year, DSCR path by scenario, cash and debt service comparison.
- Covenant checks only against user-entered thresholds with source.
- Credit tab UI in the approved Private Bank look.
- Credit memo A4 PDF snapshot plus CSV/XLSX trace, with the hypothetical/actual label on all exports.
- Academy Learn cards for credit formulas.
- Schema v6, additive, with tested rollback; immutable credit snapshots.

### Out of scope (later levels or not planned)

- Screener, macro series and FX conversion (Level 07). Level 06 does no currency conversion.
- Portfolio and performance (Level 08); full Research workspace authoring (Level 09).
- Probability of default, credit ratings or scores, automatic approve/decline, lender pricing.
- Bank regulatory credit models, IFRS 9 expected-credit-loss calculations, collateral valuation models.
- Intra-period (daily) accrual, compounding between payments, payment holidays beyond a simple grace period.
- Quarterly historical statements (history is annual, as in Levels 03–05). Loan instalments may be monthly or quarterly, but they are summed into annual analysis periods.
- Islamic financing structures (murabaha, ijara) as separate credit products; could be a later addition.
- Any live data, network access or external service.

## 3. Borrower dossier and loan terms (design)

### 3.1 Hypothetical / Actual label

- Every dossier has `lending_label` = **Hypothetical** or **Actual**, required, with no default silently applied; a new dossier starts as Hypothetical and shows it.
- The label appears on the Credit tab header, in the inspector, and on **every page** of the memo PDF and in the CSV/XLSX exports.
- Hypothetical memo banner: "HYPOTHETICAL LOAN — educational analysis, not an actual lending decision."
- Actual memo banner: "Actual loan terms as entered — owner analysis, not a lender decision."

### 3.2 Loan terms captured

| Field | Meaning | Rule if missing or invalid |
|---|---|---|
| Principal | Amount drawn (single draw at the draw date in Level 06) | Missing → schedule N/A; ≤ 0 → Blocked |
| Currency | Currency of the loan | Must equal the CFADS currency; mismatch → Blocked (no silent FX) |
| Draw date | Date the principal is outstanding from | Missing → dates N/A, periods numbered instead |
| Tenor / number of instalments | Length of the loan | Missing → N/A; not a whole number of periods → Blocked |
| Rate type | Fixed, or variable (reference + margin) | Variable needs a rate path per period with source; missing path → N/A |
| Annual nominal rate | Yearly rate as a fraction (0.10 = 10%) | Missing → N/A (not zero); negative → Blocked; explicit 0 is allowed (G022) |
| Rate basis | How the periodic rate is found | Default: nominal annual rate ÷ instalments per year (section 4.2) |
| Amortization type | Equal principal, annuity, interest-only, bullet with balloon, custom principal | Missing → N/A |
| Instalment frequency | Annual, semi-annual, quarterly, monthly | Missing → N/A |
| Fees | Upfront fee, periodic fee, exit fee, each as amount or % | Missing → shown "not entered", not added as 0 to totals without a note |
| Balloon | Amount due at maturity on top of normal payments | Missing balloon for balloon type → N/A |
| Grace periods | Number of first periods with no principal (interest still due unless stated) | Default 0, shown |
| Collateral, seniority | Free-text notes with source | Optional; shown as entered |
| Covenants | Name, metric, operator (≥ / ≤), threshold, source, date | No threshold entered → "No covenant threshold entered"; never guessed |
| Source / rationale | Where the terms come from or why they were assumed | Required for Actual; for Hypothetical a rationale is required |

### 3.3 Timing convention (proposed default)

- Payments are made **in arrears** at the end of each instalment period. The first payment is one instalment period after the draw date.
- Interest for a period = opening balance of that period × periodic rate. No interest accrues before the draw date.
- Annual analysis periods are **calendar years** (1 Jan–31 Dec), matching DEMO-CORP's fiscal year end 12-31. Each instalment belongs to the analysis period that contains its payment date.

## 4. Loan schedule formulas

### 4.1 Schedule columns

For each instalment k: payment date, opening balance, periodic rate, interest, scheduled principal, balloon (if due), fees due, **debt service** = interest + principal + balloon + fees due in that instalment, closing balance.

- Closing balance = opening balance − scheduled principal − balloon.
- Checks: closing balance ≥ 0 always; final closing balance = 0 exactly; sum of principal paid (including balloon) = principal drawn.

### 4.2 Periodic rate

- periodic rate = annual nominal rate ÷ m, where m = instalments per year (annual 1, semi-annual 2, quarterly 4, monthly 12). Example: 12% nominal, monthly → 1% per month.
- Day-count conventions (Actual/365, 30/360) are **not** used in Level 06; the chosen basis is shown in the inspector and memo.

### 4.3 Amortization types

| Type | Principal rule | Payment |
|---|---|---|
| Equal principal | Principal ÷ number of principal-paying periods, each period | Falls over time as interest falls (G022, G023) |
| Annuity (equal instalment) | Payment A = P × i ÷ (1 − (1 + i)^−n); principal = A − interest | Constant payment; interest share falls |
| Annuity, zero rate | A = P ÷ n (the formula above divides by zero when i = 0) | Equal principal |
| Interest-only then balloon | Principal 0 until maturity; full principal at maturity | Interest each period, principal at end |
| Balloon with amortization | Normal amortization on the full principal, plus balloon due at maturity | Last payment includes the balloon |
| Custom principal | Principal amounts entered per period with rationale | As entered; must sum to principal |

- **Grace period:** during grace, scheduled principal = 0 and interest is paid (unless the dossier says interest is capitalized, which is not supported in Level 06 and shows "not supported").

### 4.4 Decimal and rounding rules

- All arithmetic uses `Decimal` from validated strings, never float (ADR-002). Values are stored as canonical decimal text.
- **Internal precision:** full 28-digit Decimal; no intermediate rounding.
- **Contract rounding (optional, off by default):** if the dossier says payments are rounded to currency minor units, each interest amount is rounded half-up to 2 decimals, and the **final** instalment is adjusted so the closing balance is exactly zero. The rounding difference is shown on the final line.
- **Display rounding only:** amounts shown with 2 decimals and DSCR as 1.20x; full precision stays in tooltips, inspector and exports.
- Missing is not zero: a missing rate gives N/A, an entered 0% is a real zero rate.
- Negative principal, negative rate, payment smaller than interest due (negative amortization) → Blocked with reason.

### 4.5 Golden and independent schedule cases

| Case | Inputs | Expected |
|---|---|---|
| G022 zero rate | Principal 1000, 4 periods, 0% | Each principal 250; each debt service 250; final balance 0 |
| G023 interest | Principal 1000, 2 periods, 10% per period, equal principal, no fees | Debt service [600, 550]; final balance 0 |
| Annuity (proposed) | Principal 1000, 2 periods, 10% | A = 576.190476…; P1 interest 100, principal 476.190476…; P2 interest 52.380952…, principal 523.809524…; balance 0 |
| Balloon (proposed) | Principal 1000, 4 annual periods, 10%, equal principal 200 on amortizing part, balloon 200 at maturity | Debt service 300, 280, 260, 440; balances 800, 600, 400, 0 |
| Monthly annuity, contract rounding (proposed) | Principal 1200, 12 monthly, 12% nominal (1%/month) | A = 106.6185…, rounded 106.62; month 12 payment 106.60; total interest 79.42; final balance 0.00 |
| Irregular final payment (proposed) | Principal 1000, 3 periods, 0%, equal principal, no rounding | 333.333… each; with contract rounding 333.33, 333.33, 333.34; final balance 0 |
| Grace (proposed) | Principal 1000, 4 periods, 10%, 1 grace period, equal principal after | P1 debt service 100 (interest only); then principal 333.333… per period |
| Refinance (proposed) | Only when entered: at a refinance date the old balance is repaid by a new loan with its own terms | Old loan closes at refinance; new schedule starts; refinance fee shown separately |

All proposed cases were computed independently with Python `decimal` during Part A. They will be written as test fixtures in Part B; the kit fixtures are not edited.

## 5. CFADS and DSCR

### 5.1 CFADS definition (proposed default, always shown)

**CFADS = CFO + cash interest paid − capex**

- CFO already subtracts interest (and tax), so interest is added back once. It is not added back twice.
- Capex is subtracted in full because the demo does not separate maintenance from growth capex. If the owner enters a maintenance-capex figure with source, it replaces total capex and is labelled "maintenance capex (owner-entered)".
- Taxes are left as paid inside CFO (no tax add-back).
- If CFO, interest or capex is missing → CFADS **N/A** with the missing item named. A reported zero stays zero.
- Source: historical year (Level 03 facts) or a Level 04 forecast year (forecast run ID and scenario stored). Forecast-based CFADS is labelled "Projected (scenario …)".

### 5.2 Adjusted CFADS

- Adjusted CFADS = unadjusted CFADS + Σ adjustments.
- Each adjustment has: amount (positive or negative), description, **source**, **rationale**, **recurrence** (recurring / one-off), author and date.
- An adjustment without source or rationale is not applied; it is listed as "incomplete adjustment".
- One-off adjustments are shown but flagged "one-off — may not recur".
- The unadjusted case is **always** shown next to the adjusted case; adjustments never replace it.

### 5.3 DSCR

- **DSCR = CFADS ÷ scheduled debt service**, over the same analysis period.
- Scheduled debt service for a period = sum of interest + principal + balloon + periodic fees of all **included** facilities whose payments fall in that period. Upfront fees paid at draw are shown separately and not counted as periodic debt service unless the owner chooses to include them (shown).
- **Unadjusted DSCR** uses unadjusted CFADS; **adjusted DSCR** uses adjusted CFADS; both use the same debt service.
- Period mismatch (for example annual CFADS against one quarter of debt service, or different period ends) → **Blocked** (G021).
- Debt service = 0 → DSCR **N/A** ("no scheduled debt service in this period").
- Debt service missing (for example existing debt without a schedule) → DSCR **N/A** ("debt service not entered"), never treated as zero.
- Negative CFADS → DSCR is computed and shown as negative, with warning "cash flow does not cover debt service"; it is not hidden.
- Currency mismatch between CFADS and debt service → Blocked; no conversion.

### 5.4 Golden and demo DSCR values

| Case | Inputs | Expected |
|---|---|---|
| G020 | CFADS 120, debt service 100, periods match | 1.2x Ready |
| G021 | CFADS 120, debt service 100, periods do not match | Blocked |
| Zero debt service | CFADS 120, debt service 0 | N/A |
| Historical DEMO-CORP 2025 (derived) | CFO 70 + interest 20 − capex 80 = CFADS 10 | CFADS 10; DSCR N/A until a loan schedule exists |
| Forecast DEMO-CORP 2026 Base (derived from Level 04 hand-calc forecast) | CFO 95.619048 + interest 23 − capex 88 | CFADS 30.619048 |

### 5.5 Demo hypothetical loan (labelled synthetic educational terms)

Hypothetical loan to DEMO-CORP: principal 60 XTS, drawn 31 Dec 2025, 4 annual instalments, fixed 10% nominal, equal principal (15 per year), no fees, no balloon. Debt service by year: 2026: 21; 2027: 19.5; 2028: 18; 2029: 16.5. Balances at year end: 45, 30, 15, 0.

| Year | CFADS (Base forecast, fixed at 2026 value for illustration) | Debt service | DSCR unadjusted |
|---|---|---|---|
| 2026 | 30.619048 | 21 | 1.458050x |
| 2027 | 30.619048 | 19.5 | 1.570208x |
| 2028 | 30.619048 | 18 | 1.701058x |
| 2029 | 30.619048 | 16.5 | 1.855700x |

- In Part B the demo will use each forecast year's own CFADS; the table above holds CFADS at the 2026 value only to show the arithmetic. The plan marks this clearly so it is not mistaken for a forecast result.
- **Adjusted example:** one labelled adjustment +5 ("owner's illustrative add-back", one-off) in 2026 → adjusted CFADS 35.619048; adjusted DSCR 1.696145x; unadjusted stays 1.458050x.
- **Existing debt warning:** DEMO-CORP also has existing debt of 230 with interest 23 in 2026, but no principal schedule. If the owner chooses "include existing debt", its interest is added but principal is unknown, so total debt service is **N/A** with reason, not 21 + 23.

## 6. Scenarios, refinancing and covenants

### 6.1 Credit scenarios

- Base, Adverse, Favorable, Custom. Each assumption stores value, unit, basis, source or rationale and author, like Level 04.
- Adverse drivers (mandate section 16): sales, margin, collection, capex, rates and currency. Sales, margin, collection and capex flow through a linked Level 04 forecast scenario, so CFADS changes through the forecast. Rate changes apply only through a modelled schedule.
- **Fixed debt service in Adverse:** allowed only when the loan is fixed-rate and no refinance is entered. The screen and memo then say: "Adverse case holds debt service fixed because the loan is fixed-rate and no refinancing is entered."
- **Variable rate:** the Adverse case must use a rate path (reference rate + margin per period, with source). Without a path, Adverse debt service is N/A.
- **Currency assumption:** recorded as a note in Level 06; no conversion is computed (FX belongs to Level 07). A foreign-currency loan cannot be compared with CFADS in another currency → Blocked.
- Illustrative Adverse (proposed): CFADS 20% lower → 24.495238 in 2026; debt service fixed at 21 (fixed-rate, no refinance) → DSCR 1.166440x.

### 6.2 Refinancing

- A refinance is a separate scenario that the owner enters: refinance date, amount repaid, new principal, new rate, new tenor, new amortization, fees.
- Without an entered refinance, no refinance is modelled or suggested.
- At the refinance date the old loan's balance is repaid; the new loan's schedule starts. The fee is shown separately.
- The memo shows "before refinance" and "after refinance" schedules.

### 6.3 Covenants

- A covenant flag appears only for a threshold the owner entered with a source and date (for example "DSCR ≥ 1.25 per loan agreement, dated …").
- Status: **Met**, **Breach**, or **Not tested** (no threshold, or metric N/A), each with text, not colour alone.
- Headroom = actual − threshold (or threshold − actual for ≤ covenants), shown with the definition.
- No hardcoded covenant levels; no automatic approval or decline; no probability of default or rating.

### 6.4 Cash and liquidity runway

- Cash available at each period end (historical or forecast) compared with debt service due.
- Runway is shown only when cash and a cash-burn definition are available; otherwise N/A. Negative forecast cash is shown as a shortfall (Level 04 rule: no automatic financing).

## 7. Data model and migration

Proposed **schema v6** (`0006_credit.sql`), additive only:

| Table | Purpose |
|---|---|
| `credit_dossier` | issuer, lending_label (Hypothetical/Actual), borrower profile, purpose, currency, collateral notes, seniority, author, created_at, updated_at |
| `credit_facility` | dossier, name, principal, currency, draw_date, instalments, frequency, rate_type, annual_rate, rate_basis, amortization_type, balloon, grace_periods, rounding mode, source_or_rationale, revision |
| `credit_fee` | facility, kind (upfront/periodic/exit/refinance), amount or percent, timing, source |
| `credit_rate_path` | facility, period, annual rate, reference, margin, source (variable-rate loans) |
| `credit_custom_principal` | facility, period, principal amount, rationale |
| `credit_refinance` | scenario revision, old facility, refinance date, repaid amount, new facility, fee, rationale |
| `credit_adjustment` | dossier, scenario revision, period, amount, description, source, rationale, recurrence, author |
| `credit_covenant` | dossier, name, metric, operator, threshold, source, source_date |
| `credit_run` | dossier, scenario revision (Level 04 `scenario_revision` reused for Base/Adverse/Favorable/Custom), linked forecast_run, status, input hash, model version, result JSON, warnings, stale flag |
| `credit_snapshot` | immutable memo snapshot: dossier, run, lending_label, assumptions, PDF/CSV/XLSX paths and SHA-256, versions, created_at |

- Credit scenarios reuse the Level 04 `scenario` table (kinds Base/Adverse/Favorable/Custom). Credit-specific assumption keys are prefixed `credit.` so they cannot collide with forecast keys.
- `model_snapshot.kind` has a CHECK limited to forecast/valuation, and `bank_snapshot.kind` is limited to bank kinds; credit memos use the new `credit_snapshot` table, avoiding table rebuilds.
- **Migration:** existing runner, which copies a `*.pre-migrate` snapshot first and restores it on failure.
- **Rollback plan:** restore the pre-migration snapshot (schema v5). Tested by migrating v5 → v6, checking new tables and existing Level 04/05 data (including bank runs and snapshots), then restoring and confirming v5 is intact. A forced failure in v6 must leave v5 usable.
- Backup/restore already covers `reports/`; credit memos are stored there.
- Amounts stored as decimal TEXT (ADR-002).

## 8. Affected files (proposed)

- New: `src/vanguard/domain/engine/credit_schedule.py` (loan schedule, amortization types, rounding, refinance), `domain/engine/credit_dscr.py` (CFADS, adjustments, DSCR, alignment, covenants); credit registry entries in `domain/engine/registry.py` (1.3.0).
- New: `infrastructure/migrations/0006_credit.sql`, `infrastructure/repositories/credit_repo.py`, `infrastructure/credit_pdf.py` (memo; calls `writer.setResolution(150)`).
- New: `application/credit.py` (dossier, schedules, runs, stale handling, snapshots, exports); demo credit loader with labelled hypothetical terms.
- New: `presentation/credit.py` (Credit tab).
- Changed: `presentation/shell.py` (Credit tab live), `infrastructure/export.py` (CSV/XLSX trace), version bump to `0.6.0`.
- Tests: `tests/unit/test_level06_schedule.py`, `tests/unit/test_level06_dscr.py`, `tests/integration/test_level06_credit.py`, `tests/integration/test_level06_memo_pdf_layout.py`, `tests/e2e/test_level06_ui.py`; update tab-state and schema-version assertions.

## 9. UI design (approved Private Bank look)

- **Look:** ivory `#FBF8F1` background, white surfaces, burgundy `#781D35` headings and selection, brass `#C9A24D` rules used sparingly, green `#177653` and adverse `#B94B50` with text cues, Libre Baskerville headings, Inter data, tabular digits. Light-first; no gradients, no shadows, no 3D; missing points are gaps, not interpolated. Text sized for older readers.
- **Credit tab (live):** borrower selector; dossier header with a clear **HYPOTHETICAL** or **ACTUAL** badge; sub-views **Dossier**, **Schedule**, **Coverage**, **Scenarios**, **Memo**.
- **Dossier:** borrower profile and purpose; loan terms form with source/rationale fields; fees; covenants list; validation messages next to fields.
- **Schedule:** table (date, opening, rate, interest, principal, balloon, fees, debt service, closing); balance line chart; maturity bars by year; refinance toggle that opens a separate refinance form.
- **Coverage:** CFADS build-up table (CFO, + interest, − capex) with sources; unadjusted and adjusted CFADS and DSCR side by side; adjustments table with source, rationale and recurrence; DSCR path chart for Base and Adverse; covenant flags.
- **Scenarios:** case selector, assumptions with provenance, the fixed-debt-service note, variable-rate path editor, cash vs debt service chart.
- **Memo:** preview, owner verdict and notes fields, export buttons (PDF, CSV, XLSX).
- **Inspector:** selected value shows formula, version, definition, operands with fact or input IDs, sources, period alignment, status and warnings, plus Learn.
- **Banks:** credit analysis of a bank as borrower is marked "not designed for banks in Level 06" unless the owner chooses otherwise (decision 3).
- **Narrow windows:** checked at 1024 px wide; buttons and labels must not clip (lesson from Levels 04–05).
- **Honest states:** empty ("No credit dossier yet"), N/A with reason, Blocked with reason, stale ("Inputs changed — rerun"), demo (SAMPLE MODE).

## 10. Credit memo, exports and Academy

- **Credit memo (A4 PDF snapshot):** cover (borrower, Hypothetical/Actual banner, scenario, currency, as-of, status, SAMPLE MODE for demo); business overview; historical record; sources; loan terms (hypothetical or actual); loan schedule; repayment analysis with unadjusted and adjusted DSCR; scenarios and sensitivity; covenant checks with sources; potential mitigating factors and risks entered by the owner; limitations; **owner verdict** (free text, never generated as approve/decline); model and registry versions; page numbers.
- Every page footer repeats the hypothetical/actual label. CSV/XLSX traces include a `lending_label` column.
- Snapshot immutable; later edits mark runs stale but do not change saved memos.
- `writer.setResolution(150)` is required. Every PDF page is rendered to PNG with `pdftoppm` and inspected visually; a layout test checks text positions (as in Levels 04–05).
- **Academy:** Learn cards for amortization types, zero-rate loans, balloon payments, rounding of final payments, CFADS, DSCR, unadjusted vs adjusted, period alignment, refinancing, and covenants. Exercises use G020–G023 and the proposed cases; progress stays isolated.

## 11. Part B implementation sequence (after approval)

1. Confirm Level 05 acceptance record (already in `f9dde14`); copy the approved plan to `plans/level-06.md`.
2. Schema v6 migration with snapshot and rollback test; credit repository.
3. Loan schedule engine; G022, G023 and independent balloon, annuity, rounding, grace and irregular-final-payment tests.
4. Refinance scenario, only when entered.
5. CFADS and DSCR engine; G020, G021, zero debt service, missing debt service, adjustments, currency mismatch.
6. Scenarios: linked forecast CFADS, Adverse fixed-debt-service note, variable-rate path, covenants with user thresholds.
7. Application services: runs with hashes, stale invalidation from facts and forecast runs, snapshots, exports.
8. Credit tab UI in the Private Bank look; demo hypothetical dossier for DEMO-CORP.
9. Credit memo PDF, CSV/XLSX trace, Academy lessons.
10. End-to-end test: open dossier → schedule → DSCR → add adjustment → Adverse → enter refinance → covenant → memo → edit terms (stale) → snapshot unchanged → backup → restore.
11. Full regression, lint, format, type check, install, offline launch; screenshots and PDF pages inspected visually; evidence and handoff (status REVIEW).

## 12. Proposed commands

```bash
cd /workspace/vanguard-os
QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q tests/unit/test_level06_schedule.py tests/unit/test_level06_dscr.py
QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q            # full regression (Levels 01-06)
.venv/bin/ruff check src tests scripts
.venv/bin/ruff format --check src tests scripts
.venv/bin/mypy src
bash packaging/install.sh --prefix /tmp/vg-l06-prefix
unshare -rn env QT_QPA_PLATFORM=offscreen VANGUARD_DATA_DIR=/tmp/vg-l06 /tmp/vg-l06-prefix/bin/vanguard-os diagnose --workspace demo
unshare -rn env QT_QPA_PLATFORM=offscreen VANGUARD_DATA_DIR=/tmp/vg-l06 timeout 4 /tmp/vg-l06-prefix/bin/vanguard-os
pdftoppm -r 110 -png evidence/level-06/reports/DEMO-CORP_credit_memo.pdf evidence/level-06/pdfcheck/page
(cd /workspace/vanguard-intake && sha256sum -c MANIFEST.sha256 --quiet)
```

**Manual demo (owner):** open Demo workspace → DEMO-CORP → Credit → see HYPOTHETICAL badge → Dossier with the demo loan (60 XTS, 4 years, 10%, equal principal) → Schedule shows debt service 21 / 19.5 / 18 / 16.5 and balance ending 0 → Coverage shows CFADS and unadjusted vs adjusted DSCR (for example 1.458050x and 1.696145x for 2026 with the illustrative +5 adjustment) → try quarterly debt service against annual CFADS → Blocked → Scenarios → Adverse shows the fixed-debt-service note → enter a refinance → new schedule appears → enter a covenant threshold with source → flag shown → Memo → export PDF and check the hypothetical label on every page → Learn card for DSCR.

## 13. Acceptance criteria mapped to P06

| ID | Requirement | Measurable check |
|---|---|---|
| P06-01 | Loan schedule handles zero rate, interest, balloon and source assumptions | G022 gives 250 per period and final balance 0; G023 gives [600, 550]; balloon case gives 300, 280, 260, 440; annuity case matches 576.190476…; irregular final payment with rounding ends at 0; contract-rounding monthly case ends at 0.00 with final payment 106.60; negative principal or negative amortization → Blocked; missing rate → N/A, entered 0% → zero-rate schedule; every schedule shows source/rationale of terms; sum of principal repaid = principal drawn |
| P06-02 | DSCR aligned, both raw and adjusted cases, refinance explicit | G020 = 1.2 within 0.000001; G021 → Blocked; zero debt service → N/A; missing existing-debt schedule → N/A; unadjusted and adjusted DSCR shown side by side; adjustment without source or rationale not applied; one-off flagged; currency mismatch → Blocked; refinance appears only when entered, with before/after schedules; Adverse fixed debt service only for fixed-rate loans without refinance and states why; variable rate without path → N/A |
| P06-03 | Hypothetical/actual memo and scenario rationale visible | Memo PDF shows the Hypothetical or Actual label on every page; CSV/XLSX include the label; memo contains sources, scenario names and assumption rationale, limitations and owner verdict; no approve/decline, rating or probability of default text generated; covenant flags only with user-entered sourced thresholds; PDF pages rendered and inspected, no squashed or overlapping text; snapshots unchanged after edits |

Cross-cutting checks: all 115 existing tests still pass; schema v6 rollback to v5 tested; no new dependency; offline launch works; 1024 px screenshots show no clipped labels; Omarchy/Wayland/4 GB checks recorded as Not run unless the owner runs them.

## 14. Fixture gaps

- **No credit fixture at all.** The kit has no borrower dossier, loan terms, CFADS definition, debt schedule, adjustment or covenant data. Only the four golden cases G020–G023 exist, and they are single-formula checks.
- DEMO-CORP has no loan schedule for its existing debt (non-current debt 200 in 2024, 230 in 2025) and no principal repayment data, so existing-debt service is missing.
- DEMO-CORP has no maintenance vs growth capex split, no lease payments, and no cash interest paid separate from interest expense.
- Only two historical years (2024, 2025), annual only.
- No balloon, annuity, grace, rounding or refinance fixture in the kit; the proposed cases in section 4.5 were computed independently for this plan.
- No real DSE borrower data (later, entered locally by the owner).
- Consequence: the demo uses DEMO-CORP history and the Level 04 forecast for CFADS, plus a clearly labelled **hypothetical** loan with synthetic educational terms. Nothing is presented as a real loan.

## 15. Assumptions and risks

| Assumption / risk | Mitigation |
|---|---|
| No credit fixture could tempt invented "reported" loans | Demo loan labelled hypothetical and synthetic; missing stays N/A |
| Interest double counted or missed in CFADS | CFADS = CFO + interest − capex, build-up shown; test compares with hand calculation |
| Existing debt ignored or treated as zero | Existing debt service N/A until its schedule is entered; warning shown |
| Period mismatch gives a misleading DSCR | Alignment check → Blocked (G021); instalments summed into the analysis period |
| Rounding leaves a tiny balance | Final instalment adjusted; final balance must be exactly 0 |
| Refinance assumed silently | Refinance only from an entered scenario; test checks none appears otherwise |
| Adverse case hides rate effects | Fixed-debt-service note; variable rate needs modelled path |
| Memo read as a lending decision | Hypothetical/actual banner on every page; owner verdict only; no PD or approval |
| Annuity formula with zero rate divides by zero | Special case A = P ÷ n |
| Snapshot PDF layout regression | `setResolution(150)`; render pages to PNG and inspect; layout test |
| Narrow window clipping | 1024 px screenshots inspected |
| 4 GB RAM laptop, Omarchy/Wayland | Still Not run; bounded schedules (max periods configurable, default limit 600 instalments) |

## 16. Decisions needing Yamen's approval

1. **Level 06 plan and Part B execution.** Recommended: approve as written.
2. **Demo borrower and loan.** Recommended: DEMO-CORP as borrower with a labelled hypothetical loan (60 XTS, drawn 31 Dec 2025, 4 annual instalments, fixed 10%, equal principal, no fees).
3. **Which issuers.** Recommended: corporate borrowers in Level 06; banks show "credit analysis of banks is not designed in Level 06".
4. **Hypothetical/Actual label.** Recommended: required on every dossier, default Hypothetical, shown on every page and export.
5. **Timing and rate convention.** Recommended: payments in arrears at period end; periodic rate = nominal annual rate ÷ instalments per year; no day-count conventions; annual calendar analysis periods.
6. **Amortization types.** Recommended: equal principal, annuity, interest-only with balloon, balloon with amortization, custom principal; simple grace period with interest paid.
7. **Rounding.** Recommended: full Decimal precision internally; optional contract rounding to 2 decimals with the final instalment adjusted to end at exactly 0; display rounding only on screen.
8. **CFADS definition.** Recommended: CFO + cash interest paid − capex (total capex unless a sourced maintenance capex is entered); build-up shown.
9. **CFADS source for future years.** Recommended: linked Level 04 forecast scenario, labelled "Projected"; historical years from Level 03 facts.
10. **Debt service scope.** Recommended: the analysed loan(s) by default; existing debt included only if the owner chooses and its schedule is entered, otherwise N/A.
11. **Adjustments.** Recommended: applied only with source and rationale; recurrence recorded; one-off flagged; unadjusted always shown.
12. **Fees.** Recommended: periodic fees counted in debt service; upfront fees shown separately, not counted unless chosen.
13. **Refinancing.** Recommended: separate scenario, only when entered, with before/after schedules.
14. **Adverse fixed debt service.** Recommended: allowed only for fixed-rate loans with no refinance, with the reason shown; variable rate needs a rate path.
15. **Covenants.** Recommended: checked only against thresholds you enter with source and date; no hardcoded levels.
16. **Currency.** Recommended: loan and CFADS must share a currency; mismatch → Blocked; no conversion; currency shown as printed (XTS).
17. **Credit memo.** Recommended: A4 PDF snapshot plus CSV/XLSX trace in `reports/`, label on every page.
18. **Dependencies.** Recommended: no new dependency.
19. **Commits and push.** Recommended: local checkpoint commits allowed; push to GitHub only when you ask.

## 17. Not run (with reasons)

- Level 06 implementation and tests: not started; awaiting approval.
- Omarchy laptop check, Wayland, real 4 GB RAM limit: still Not run; no owner results received.
- Owner pilot with a real borrower: later, entered locally by the owner, outside the repo.
