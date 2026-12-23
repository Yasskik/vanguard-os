# Financial methodologies and interpretation

[Documentation home](../../README.md) · [Financial engine contract](../FINANCIAL_ENGINE_CONTRACT.md)

This guide explains the implemented analytical concepts and how to review them; the formula registry and executable engines determine exact runtime behavior. The application is educational and not an independent financial audit or regulated advice service. Example values below are fictional and not market observations.

## 1. Data conventions

The domain uses Decimal for authoritative financial data. SQLite persists financial quantities as validated text or appropriate exact types; UI labels and chart coordinates can be display-rounded. The exact trace and result status matter more than a rounded chart label.

A fact needs an issuer, account definition, reporting period/scope, currency, denomination regime, scale and source locator. For example, 150 reported in millions is 150,000,000 currency units; record the original scale rather than guessing. A source hash identifies specific bytes, not whether the issuer's claim is true. Preserve source revisions and use comparable neighboring periods for averages and growth.

Do not aggregate unlike currencies or denomination regimes; explicit dated FX pairs are needed. Do not equate missing with zero. Treat missing denominators, negative equity, unreconciled statements, incompatible periods, stale prices and unsupported calculations according to their warnings/status rather than substituting your own denominator.

## 2. Corporate historical analysis

| Metric | Simplified relationship | Critical interpretation |
| --- | --- | --- |
| Balance check | Assets − liabilities − equity | A nonzero difference requires investigation, not a plug |
| Net working capital | Current assets − current liabilities | Not equivalent to forecast operating working capital |
| Current ratio | Current assets / current liabilities | Denominator positive; inventory and cash quality matter |
| Gross margin | Gross profit / comparable revenue | Compare like definitions; not the same as operating margin |
| Operating margin | Operating profit / comparable revenue | Check operating/nonoperating classification |
| Net margin | Net profit / comparable revenue | Nonrecurring and financing effects can distort comparison |
| ROA | Net income / appropriate average assets | Match the period and scope; absent prior balances qualify |
| ROE | Common-attributable net income / average comparable equity | Book equity is not regulatory capital; zero/negative equity needs qualification |
| Revenue growth | Current / comparable previous revenue − 1 | Period length, currency and comparable scope must align |
| Cash reconciliation | Opening cash + cash movements + disclosed other/FX effects = closing cash | Check cash definition; don't double count movements |

Example: assets of 900,000, liabilities of 400,000, equity of 500,000 reconcile. Current assets of 200,000 and current liabilities of 100,000 imply NWC of 100,000 and current ratio of 2.0x. Neither number alone establishes solvency.

Look for the specific registry definition and trace if an item uses additional eligibility or period conventions.

## 3. Forecasting and corporate valuation

Forecasts are user-specified scenarios, not known future facts. The corporate engine models annual statements with explicit growth, margins, operating working capital, investment, tax and financial assumptions. Check balance at each period. A negative cash figure is a financing issue, not permission to assume refinancing.

FCFF concept:

```text
FCFF = EBIT × (1 − tax rate) + depreciation & amortization
       − capital expenditure − change in operating NWC
EV   = Σ FCFF_t / (1 + WACC)^t + discounted terminal value
TV   = FCFF_(n+1) / (WACC − terminal growth)
```

WACC and growth must be compatible with the flow's currency/inflation basis; stable growth must be less than WACC. FCFF is cash flow for capital providers, not dividends or accounting earnings. Review the enterprise-to-equity bridge (eligible nonoperating assets, debt, other claims) and dated shares. Unavailable inputs can block a value per share.

Fictional perpetuity example: next-period stable FCFF of 100, WACC 10%, perpetual growth 2% implies terminal value of 1,250 at the end of the explicit forecast. Discount it back separately. Sensitivity across discount rate/growth helps quantify uncertainty. Never treat a single DCF estimate as a guaranteed trade price.

## 4. Banks

Bank financing and liquidity are integral to operations. Use banking measures and bank-oriented equity valuation; corporate DCF is blocked for banks by default.

| Measure | Concept | Important qualification |
| --- | --- | --- |
| NIM | Net interest income / comparable average earning assets | Check period/annualization and earning-asset definition |
| NPL ratio | Reported gross NPL / compatible gross loans | Do not use net loans as a proxy |
| Coverage | Applicable provision / relevant nonperforming exposure | Check provisioning and scope, not generic regulatory assumptions |
| Loan-to-deposit | Comparable loans / deposits | Funding metric, not liquidity guarantee |
| CAR | Eligible regulatory capital / risk-weighted assets | Book equity cannot replace eligible regulatory capital |
| DDM | Present value of distributions to common owners and terminal value | Cost of equity > growth for a stable perpetuity |
| Residual income | Starting book equity + present value of earnings above the equity capital charge | Assess book equity roll-forward and clean-surplus assumptions |

Stress scenarios are educational parameter changes; they are not regulatory stress-test certification. Do not infer a loan default or deposit safety from one ratio.

## 5. Credit

Loan schedules use explicit loan terms, timing and cash flow. Scheduled debt service includes applicable principal and interest; distinguish planned payments from actual transfers. CFADS is cash flow available for debt service under the documented definition. DSCR = period CFADS / scheduled debt service. Adjustments must have a reason and evidence and be separately identified from unadjusted CFADS. A missing debt-service denominator is not a zero DSCR. Fixed debt service under stress is a scenario assumption, not a guarantee.

Example: CFADS 120 and debt service 100 means 1.20x for that defined period. A shock reducing CFADS to 80 with unchanged debt service yields 0.80x; it is a modeled shortfall, not a prediction.

## 6. Market and portfolio

Manually entered observations should preserve quote date, source, currency/regime, unit/type, and release date where relevant. Check price-only vs total-return definitions; use compatible observations in each comparison. Macro index normalization is a research analysis, not a formal restatement of accounts.

Cash-equity ledger events are recorded independently from hypothetical comparisons. Weighted average cost is the recorded owner-approved baseline. Buying adds cost to the holding; partial sales allocate cost according to the policy rather than guessing a new basis. External cash contributions and withdrawals are not investment income; dividends and internal trades are not external flows.

NAV concept: cash + compatible marked holdings − supported liabilities. Missing marks must qualify/block aggregate values as appropriate, not impute zero. A price without matching currency/regime/date/source may be ineligible.

Time-weighted return: multiply the growth factors for valid subperiods and subtract 1, with valuations at external-flow boundaries. Example: two valid subperiods +10% and −5% give (1.10 × 0.95) − 1 = 4.5%. Do not calculate exact TWR when required marks are absent. Advanced risk analytics and unsupported assets are not implied by the presence of a Portfolio tab.

## 7. Formula trace model

A FormulaTrace is immutable and inert, not executable expression text. It contains a metric/model ID and version, status, date/scope, a topologically ordered tree of input/observed/assumption/intermediate/result/unavailable nodes, substitution, dependencies, warnings and a completeness indicator. Nodes have exact finite Decimal or absent values, unit, source IDs, date and source scale. The terminal node is the result. JSON serializes Decimal as strings, and a canonical JSON SHA-256 provides a repeatable content identifier.

The Inspector can present the actual captured inputs alongside display rounding. Archive persists traces by digest and links them to snapshots where wired. A partial trace is explicitly labelled; it does not invent missing intermediates. Not every legacy metric has complete lineage. The trace is an explanation of the authoritative engine output; it is not a second calculator and cannot prove external source authenticity.

## 8. Opportunity comparisons

The engine compares equal starting capital over one exact horizon and base currency, not nominal yields from different dates or currencies. Model version is 1.0.0. Supported classes: equity, gold, silver, Treasury bills/bonds, cash and deposits. Each class has explicit entry/exit values, quantity convention, access status and class-specific constraints. Inputs distinguish observations and assumptions and include a dated source or rationale. The maximum comparison horizon is five years.

Conceptually:
- Determine affordable quantity at the permitted whole/fractional step including explicit entry costs/premium, retaining unspent base cash.
- Translate local amounts into base currency using explicitly dated rates (local currency units per one base currency unit); never silently infer an inverse or denomination conversion.
- Include applicable dated income, costs, exit fees and taxes; keep remaining cash in ending wealth. Assumed term interest and confirmed bond schedules are distinct from a quoted annual Treasury yield.
- Calculate net base holding-period return (ending base wealth / starting base budget − 1). Annualization uses ACT/365 where meaningful. Optional cumulative inflation yields real holding-period return: (1 + nominal HPR) / (1 + cumulative inflation) − 1.
- Local HPR is distinct from base HPR; exchange changes may cause materially different results.
- Compare complete verified-available scenarios only in the relative and chart views. The percentage-point spread is the selected stock HPR minus alternative HPR, multiplied by 100. Fixed-cost break-even exit price is conditional on the supplied scenario assumptions; it is not a target prediction.
- A Treasury yield or commodity spot quote is not itself a net achievable return. Confirm actual access, terms, units, transaction costs, taxes, maturity, FX, liquidity and risks.
- Scenario forecasts do not implement historical backtesting. An analyst must write the final assessment. Rated access does not establish legal, financial or personal suitability.

Illustration: 1000 base capital buys an instrument for 950 after applicable costs, leaving 50 in cash. If the modeled net instrument proceeds and income together total 1050, ending wealth is 1100 and HPR is 10%. If inflation in that same period is 4%, real HPR is approximately 5.77%. These are educational arithmetic, not live financial advice.

## 9. Where the engine lives

Inspect [registry.py](../../src/vanguard/domain/engine/registry.py), [metrics.py](../../src/vanguard/domain/engine/metrics.py), [forecast.py](../../src/vanguard/domain/engine/forecast.py), [valuation.py](../../src/vanguard/domain/engine/valuation.py), [banking.py](../../src/vanguard/domain/engine/banking.py), [bank_valuation.py](../../src/vanguard/domain/engine/bank_valuation.py), [credit_dscr.py](../../src/vanguard/domain/engine/credit_dscr.py), [portfolio.py](../../src/vanguard/domain/engine/portfolio.py), [market.py](../../src/vanguard/domain/engine/market.py), [trace.py](../../src/vanguard/domain/engine/trace.py) and [opportunity.py](../../src/vanguard/domain/engine/opportunity.py). Verify exact conventions in code, warnings, tests and [golden cases](../../fixtures/golden_cases.json) before relying on any result.
