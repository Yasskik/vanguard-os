# Financial engine contract (normative engineering safeguards)

## Types and invariants
- Monetary/quantity values use Decimal created from validated strings or scaled integer arithmetic; not float round-trips. Store raw reporting unit and currency/denomination separately. Use explicit calculation precision/rounding context and output display rounding, not repeated intermediate rounding; financial policy documented via ADR.
- A fact is not merely a number: issuer/security, source record, raw label, normalized account, period start/end/type, published date, consolidation scope, basis (as reported, restated, adjusted or scenario), currency, scale, unit, value state, verification. Missing, invalid and not applicable are different. Reported zero is real zero.
- Define flows (period), balances (instant), ratios (dimensionless), price/share, quantities, percentages vs percentage points, FX quote direction. Refuse noncomparable inputs unless explicitly qualified and documented.
- Quality result object: metric_id, version, status (Ready/Qualified/Blocked/Stale/etc.), values/null, unit, period/dates, formula definition and dependency revision IDs, source evidence, warnings and input assumptions. Status uses domain rules, not presentation color.
- Calculation runs deterministic with frozen context and explicit clock/date; cache by canonical input/policy/formula hash. Preserve report snapshots after restatement; mark live outputs Stale when source revision changes.

## Formula registry entry template
Name/ID and version, scope/industry eligibility, learning definition, expression, variables and mapped account IDs, amount/scale/currency/sign convention, period and averaging, zero/negative-denominator behavior, precision and rounding, evidence/reference, applicability/limits, hand-worked examples and edge cases, dependent model IDs. All changes require independent golden tests and a version/revision note.

## Baseline formulas (subject to verified inputs)
| ID family | Method | Required checks |
|---|---|---|
| FS.BS | assets - liabilities - equity = reconciliation difference | scope, currency, scale, source precision tolerance |
| FS.CASH | opening cash + net operating/investing/financing flow + separately disclosed FX/other cash effects = closing cash | do not double count; compare source cash definition |
| FS.NWC | current assets - current liabilities | proper classification, same date; differs from operating NWC |
| FS.ROE | common-attributable net income / avg comparable common equity | period and numerator alignment; zero/negative equity qualified/N/A |
| FS.MARGINS | defined profit / comparable revenue | numerator definition, zero or noncomparable revenue invalid |
| CORP.FCFF | EBIT(1-tax) + D&A - capex - change in operating NWC | sign and scope; forecast assumptions |
| CORP.DCF | discounted FCFF + discounted terminal value | dated cash flow convention; WACC > stable growth; WACC and cash flow currency/real basis align |
| CORP.BRIDGE | EV + applicable nonoperating assets - debt and other equity claims | no double count; dated shares and equity scope |
| BANK.NIM | defined net interest income / average earning assets | institutional definition and annualization consistent |
| BANK.NPL | reported gross NPL/financing / gross comparable loans | no proxy from net loans, denominator or date mismatch blocked |
| BANK.CAR | eligible regulatory capital / risk-weighted assets | no substitute of book equity/RWA; no foreign generic thresholds |
| BANK.DDM | discounted dividends to common + valid terminal | cost of equity > growth for perpetuity; capacity and distribution assumptions |
| BANK.RI | book equity + PV of excess earnings | beginning book equity; equity rollforward and clean-surplus exceptions |
| CREDIT.DSCR | defined period CFADS / scheduled debt service | unadjusted and adjusted separate; no implicit refinance |
| PF.NAV | cash + all marked holdings - supported liabilities | missing/stale/duplicate marks qualify; not mark at zero |
| PF.TWR | product(1 + subperiod return) - 1 | valuation at external-flow boundaries; no dividends as external flows |
| MACRO.FX | value x verified conversion factor in correct direction | explicit currency/regime/date/purpose; rate must be positive |

## Controls by model
Corporate forecasts reconcile historical first and all 3 statements at every forecast period. Negative cash is shown and never automatically funded; explicit scenarios only. Terminal values are not facts. DCF compares to dated compatible price; nonoperating bridge items individually sourced, no silent share-count assumptions. Banks use equity-oriented valuation with institution-specific data. Credit models disclose hypo/actual, debt terms and adjustment evidence; adverse case fixed debt service is an assumption. Do not infer safety from a metric.
Portfolio baseline cash shares/ETFs only. Preserve actual/demo separation, review/unsupported ledger warning, no fabricated mark, no duplicate security holding; cash movements and corporate actions explicit. Cost basis chosen before actual events; external cash flow is not dividends/accruals or internal trades. Exact TWR only with sufficient valuations; approximate labeled methodology or N/A if insufficient. Benchmark currency/date and total/price basis disclosed.
Macro analytical index normalization is not formal IAS 29 restatement. Preserve issuer-disclosed basis, published thresholds, denomination mapping and accepted sources; no hardcoded current Syrian legal currency assumptions.
Screener excludes noncomparable inputs with reason; no ranking presented as advice. Research records analyst's own conclusion; no automated decision.

## Verification method
Fixtures supplied in fixtures/golden_cases.json are precomputed, independent of future engine code. Convert to assertions with explicit units and tolerance. Do not change expected values to match implementation without owner-approved methodology correction. Add missing, zero, negative, duplicated, stale, future-date, mixed unit, date/basis and scope regressions. Use decimal string inputs. Manually compare output with source preview, chart, export and Learning card; all should share registry result. Use no real customer data in repo.
