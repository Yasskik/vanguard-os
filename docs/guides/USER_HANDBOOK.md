# VANGUARD OS user handbook

[Documentation home](../../README.md) · [Financial methodology](METHODOLOGIES.md)

## 1. The research discipline

VANGUARD is a repeatable workflow, not an instant stock picker. Start from official financial statements, record what was actually observed, reconcile and understand the business, then distinguish your assumptions from historical facts. Always separate the evidence, the calculated estimate and your own conclusion.

Use **Demo** for practice. Everything there is fictional, including issuer names, prices, balances and observations. Use Actual only for your own material. The app does not download prices or reports. It does not parse a PDF into trusted financial facts automatically: keep the original file and enter the numbers with source references.

## 2. First research case

### Prepare your issuer
1. Open **Companies**. Create the issuer in the relevant sector/category, record its names, identifiers and reporting currency.
2. Ensure the security/instrument is distinct from the issuing company. A ticker is not an immutable identity.
3. Decide period, reporting scope (consolidated/standalone as appropriate), frequency and denomination. Do not combine quarterly and annual amounts without an explicit methodology.

### Stage and reconcile historical data
1. Gather the issuer's original reports and check their currency, unit (e.g. thousands or millions), reporting dates and any restatement.
2. Open **Data Desk**. Select the issuer and attach the source document; record enough locator detail that another reader can find each figure.
3. Stage a normalized CSV or XLSX file. Use the synthetic template files under [fixtures](../../fixtures/) as a schema example, not as real financial data.
4. Review the staging preview, account mapping, dates, scales, links and validation. Commit only correct rows. Staging is not automatically acceptance.
5. Inspect reconciliation for assets versus liabilities and equity, income and cash movement where supported. Correct erroneous imports with a revision; do not silently overwrite the original.
6. Treat a missing item as absent, not zero. Confirm whether an explicit zero was actually disclosed. Use the same currency, scope and periods for comparable inputs.

### Analyze the business
Open **Financials** for historical statements, trends, ratios, charts, forecast scenarios and dossier. Use a corporate model for ordinary companies. Open **Banking** for financial institutions; many conventional corporate ratios or FCFF forecasts are not appropriate for banks. Financial ratios alone never prove credit quality or safety.

Inspect selected values via the information action or supported metric table interaction. Record reasoning in a research note rather than treating a ratio's color as an answer. Investigate low-quality data, denominator warnings, stale observations and unusual movements.

### Model the future
- Corporate forecast: choose Base, Adverse, Favorable or Custom; record assumptions, review forecast statements, and resolve or qualify reconciliation issues. A negative cash balance signals a financing problem rather than an automatic loan.
- Valuation: supply dated discount rate, terminal assumptions, bridge items, dated shares outstanding and compatible current price. Use sensitivity ranges and compare the result to the evidence.
- Banking valuation: use DDM or residual income under assumptions about distribution, equity and capital. Avoid forcing corporate DCF onto bank statements.
- Credit: model loan terms, repayment periods, CFADS and debt service. Distinguish unadjusted cash flows from explained adjustments. Export the credit memo after reviewing scenarios.

### Compare and document
In **Macro**, enter dated FX, economic observations and source/rate conventions manually. In **Screener**, compare eligible peers on the same definition and period; mixed models and missing values qualify results.

Use **Opportunities** to analyze the expected consequences of allocating equal capital to alternative assets under multiple explicit scenarios. This is separate from the actual portfolio ledger. Freeze a comparison when satisfied and keep its evidence.

Open **Research** and record your own thesis, risks, supporting and contradicting evidence, valuation assumptions and conclusion. Review and export the immutable report; if evidence changes, create a new revision. Store the report locally with the source files.

### Monitor
Use **Portfolio** to record only actual supported transactions in Actual (and examples in Demo), reconcile cash and holdings, maintain dated valuation marks and check performance. Review **Overview** for research progress, stale items and quality warnings. Keep periodic backups.

## 3. Workspaces at a glance

| Tab | What to do | What not to assume |
| --- | --- | --- |
| Overview | Review work queues, incomplete inputs, portfolio/quality summaries | A dashboard cannot validate all source documents |
| Companies | Add issuer/security/profile; locate by name | A ticker alone is not a complete record |
| Data Desk | Attach source; stage, map, commit, revise data | An imported number is not automatically verified |
| Financials | Compare comparable historical periods, forecast, dossier | Missing balance or denominator is not zero |
| Banking | Review NIM, NPL, CAR, funding and stress | Book equity is not regulatory capital |
| Valuation | Select suitable model; view sensitivity and bridge | A target value is not a predicted price |
| Credit | Schedule debt, calculate and qualify DSCR, memo | No metric is a guarantee of loan repayment |
| Screener | Filter comparable issuer metrics and observations | Sorting is not an investment recommendation |
| Portfolio | Record events, reconcile, mark holdings, evaluate returns | Missing marks do not create zero-valued positions |
| Macro | Maintain sourced price/FX/economic observations | A manually supplied observation is not live |
| Research | Build thesis, review evidence, freeze/export | Old snapshots must not silently update |
| Academy | Explore formulas, learning paths and exercises | Synthetic lessons are not personal advice |
| Settings & Data | Theme, verified backups, new-root recovery, metadata audits | Not encrypted storage or cloud backup |
| Opportunities | Compare equal budgets and exact dates across alternatives | Scenario returns are not forecasts of market behavior |

## 4. Formula Inspector

Inspect a supported metric from its info action or by selecting a value where trace interaction is wired. Read the formula ID/version, quality status, reporting scope, exact value, displayed rounding and substitution. Expand the calculation tree to see captured operand values, dates, units, source IDs, scaling and intermediates. Distinguish a directly observed number from a derived number.

```text
Example only (fictional)
Net income:             100
Opening common equity:  800
Closing common equity: 1,200
Average equity:       1,000
ROE: 100 / 1,000 = 0.10 = 10.00%
```

An actual app trace uses the calculation's captured values, not the numbers above. If the denominator is unavailable, the trace should show N/A or qualification rather than inventing it. Partial traces honestly identify uncaptured operands.

Available inspector actions can include Copy trace, Export JSON, Archive trace, and Learn metric when a linked Academy topic is supported. Archiving stores a trace snapshot in the active workspace, while export creates a separate JSON file. The inspector is not a formula editor. If imported data changes, recalculate and archive a new result as appropriate. Do not mistake a historic trace for today's result.

## 5. Investment Opportunity Desk

Open **Opportunities**. For practice in Demo choose **Synthetic example**. For your own case choose **New** and enter:
- Comparison title, analysis as-of date, exact start/end dates, common base currency and denomination regime, and the same starting budget applied to every instrument.
- Add an instrument: equity, gold, silver, Treasury bill, Treasury bond, cash or deposit. State local currency, unit, quantity step, real-world availability, explicit access/liquidity risks, entry cost and source.
- Enter Adverse, Base and Favorable exit assumptions, fees, tax, dated cash income/cost and any necessary FX in the stated direction. Mark observed inputs and assumptions correctly. Add optional scenario inflation.
- Select an equity and a benchmark alternative for relative comparison. Calculate scenarios.

The **Results** tab reports status, availability, quantity, unspent cash, ending wealth, net holding-period return, annualized return, local and inflation-adjusted return where defined. **Relative** compares selected eligible scenarios using percentage-point spread and a fixed-cost break-even exit price. **Chart** visualizes complete verified-available scenarios only. **Evidence** retains assumptions and warnings. Incomplete or benchmark-only results are not silently promoted to executable opportunities.

After reviewing every input and warning, use **Freeze**. Open a prior snapshot from Frozen history, **Edit as revision** to make a new version, and export PDF/CSV/JSON. Write your own assessment; none is generated automatically.

Fictional comparison: an equity with 1000 starting capital and 1120 ending base wealth has 12% HPR; a deposit with 1060 ending wealth has 6%, a 6 percentage-point difference. That is not a recommendation: availability, downside, horizon, uncertainty and risks still differ.

## 6. Final checklist before using a result

- Is the source current and independently traceable? Same reporting period, currency, denomination, unit, scope?
- Do the statements reconcile? All material inputs complete and verified?
- Are assumptions clearly distinct from facts? Is the scenario internally consistent?
- Are missing/stale/qualified outputs visible in the report?
- Did you independently sanity-check critical formulas and the sign of each cash flow?
- Is the valuation model appropriate for the issuer? Are returns measured on the same horizon and currency?
- Does the thesis state uncertainty and downside rather than presenting a mechanical conclusion?
- Have you frozen the report and backed up your local files?

VANGUARD is for research and education. It is not independently certified; it does not give investment advice and should never be the sole basis for a financial decision.
