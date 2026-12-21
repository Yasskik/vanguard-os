# VANGUARD OS — Master Development Mandate (agent-readable edition)
Version 1.0 | 21 December 2026
This is a Markdown transcription of the governing PDF (text content; diagrams are in the PDF). Do not use the transcription to override the approved PDF.

## 01 | FOUNDATION | Vision and project charter

**VANGUARD OS is an offline financial research workstation, not an operating system in the technical sense. It combines repeatable analysis, learning, evidence management and decision documentation in one application.**


### Mission
Build a personal, institution-inspired research environment that lets its owner understand a company from its original disclosures to an independently reasoned investment decision. The first research universe is the Damascus Securities Exchange (DSE); the underlying application must remain adaptable to other markets, currencies, industries and reporting frameworks.

### Why it exists
- Education: connect accounting theory, university coursework and financial modeling to real financial statements.
- Research: build a durable archive of companies, annual reports, assumptions, calculations, conclusions and revisions.
- Decision support: distinguish evidence from estimates, quantify uncertainty and produce an investment thesis rather than a mechanical trade signal.
- Portfolio: maintain a truthful record of actual cash-equity investments and their performance.
- Professional development: demonstrate the owner's analytical thinking, product design and ability to supervise AI-assisted implementation.

### Success definition
A user can start with a financial report and manually enter verified data, reconcile statements, choose an appropriate industry model, investigate risks, evaluate scenarios, document a thesis and generate an export. The entire workflow remains usable with the internet disconnected.

### Boundaries
This is a private research tool, not a broker, exchange, regulated advice service, full bookkeeping ERP or certified prudential reporting system. It never submits trades, handles live execution credentials or guarantees model results. The owner is the final decision maker.
> Product promise: evidence before conclusions; understanding before automation; reliability before sophistication.


## 02 | FOUNDATION | Release scope and product rules

**Version 3.0 is a new application branch. The existing VANGUARD V2.1 Excel edition stays preserved; it remains a useful reference and independent calculation cross-check.**


### Mandatory baseline
- Offline-first and local-first: all assets, help pages, charts, fonts, calculations and databases included in installation. No network requests, telemetry, CDNs, cloud auth or external APIs at runtime.
- Single owner initially; no passwords required for unrelated online services. All research can be exported and backed up without proprietary cloud storage.
- Data are manually entered or imported from locally held files: PDF, CSV, XLSX and images. PDF extraction is assisted, never automatically trusted.
- Financial engines are industry-aware: corporate, conventional bank, adaptable financial institution profile; insurance-specific modeling deferred until separately specified.
- All material estimates, prices, FX rates, adjustments and conclusions carry a source/date or explicit scenario designation.

### Scope control
V3.0 foundation and subsequent 3.x releases may implement a broad module suite; each release must be demonstrably complete for its declared scope. Features not implemented are labelled Planned; no placeholder tabs masquerade as usable functions. Complexity is welcome only when transparent, tested and maintainable.

### Non-goals at baseline
Live quotes, news scraping, broker integration, automated trading, cloud synchronization, real-time streaming, remote access and AI inference requiring a network are explicitly outside scope. A future release may add opt-in integrations only after owner approval and threat review.

### Decision authority
The owner approves scope, definitions, brand and acceptance. AI may author code and documentation, but must disclose its role. Keep a versioned decision log and changelog; no silent formula or scope changes.
> Definition of done: working software, verified calculations, clear limits, reproducible results, documented migration and backup restoration.


## 03 | FOUNDATION | System map and module contracts

**One shared data layer feeds specialist tabs. Modules are not separate spreadsheets and do not maintain conflicting copies of the same company or market price.**


### Tabs and module responsibilities
- Overview: research pipeline, portfolio summary, data quality and tasks.
- Companies: issuer universe, instruments, sector classification, company profile and timeline.
- Data Desk: documents, source-linked statement entry, mapping, imports, validations and snapshots.
- Financials: historical financial analysis and corporate forecasts.
- Banking: bank-specific profitability, asset quality, capital, funding and stress analysis.
- Valuation: intrinsic value and comparable methods, scenario sensitivity and method suitability.
- Credit: borrower analysis, debt schedule and debt service scenarios.
- Screener: cross-company filters, peer comparisons, watchlists and manual market observations.
- Portfolio: transaction ledger, NAV, cost basis, performance and exposure.
- Macro: manually maintained economics, FX, indices and scenario assumptions.
- Research: evidence, thesis, decision history and report export.
- Academy: lessons, formula handbook, exercises, worked examples and contextual references.
- Settings & Data: backup, restore, audit, preferences, diagnostics, data exports and integrity.

### Shared contract
The current company, period, currency view and scenario are context objects shared across relevant tabs. An edit creates a revision; dependent outputs are marked stale until recalculated. Navigation retains per-tab scroll position, filters and active company. Every calculation can reveal its input lineage.
> Module boundaries are intentionally strict: the Portfolio ledger is authoritative for transactions; Data Desk for facts; Valuation for estimates; Research for analyst judgments.


## 04 | EXPERIENCE | Visual identity and design system

**Brand direction: independent institutional finance, restrained editorial precision, serious and calm. Use the approved wine-red direction but create an original mark and interface; do not reproduce the branding or screen layouts of an existing financial firm.**


### Visual palette and typography
- Primary: Wine Red #781D35. Secondary: Burgundy #531426. Accent: Muted Rose #B7657D. Use them for brand, selected states and emphasis, not every chart series.
- Light theme: #F7F7FA background, #FFFFFF surfaces, #15202B text, #C8CED7 borders. Dark theme: #10141C background, #1B2330 surfaces, #E9EDF5 text, #526075 dividers.
- Semantic: positive #177653, adverse #B94B50, warning #B77A1B, neutral #64748B. Adjust lightness by theme; never rely on color alone.
- UI typography: Inter or equivalent locally bundled sans serif, tabular numerals for financial tables, a monospaced face for identifiers/formulas. Editorial exports may use a restrained serif heading.

### Identity rules
The wordmark VANGUARD OS may use a custom V monogram and clean uppercase typography. Present the descriptor "Financial Research Workstation" on the launch screen and report covers. Do not use third-party trademarks or copied artwork. Use simple line icons, a consistent 4/8 px spacing grid, low-radius surfaces and crisp borders.

### Accessibility and interaction
Target WCAG AA contrast for normal and large text; provide keyboard focus, logical tab order, labels for controls, icon plus text for status, zoom 100-150%, theme switching and reduced motion. English interface first; Arabic/RTL and bilingual terminology are architectural requirements, with RTL UI delivery staged.

### Report identity
A4 exports use wine-red headers, neutral paper, structured tables, consistent date/currency labels, page numbers and an evidence appendix. Branding never obscures values, warnings or sources.
> Design acceptance: polished in both themes and still understandable when printed in grayscale.


## 05 | EXPERIENCE | Navigation, workspace and dashboard anatomy

**The application should feel like a research desktop: dense enough to analyze, but never crowded. Tabs represent actual workspaces rather than decorative screens.**


*See the corresponding diagram in the PDF.*


### Navigation behavior
A compact horizontal module rail (scrollable if necessary) plus a persistent context bar shows active company, fiscal period, currency basis, source status and scenario. The left pane offers a searchable universe/watchlist when useful; the right inspector exposes source details or formula inputs on demand. Ctrl+K opens command search; Ctrl+S commits a draft where supported. Unsaved changes are explicit.

### Context and resizing
Switching company updates compatible views, but never changes saved assumptions in another entity. The app must remain useful at a proposed 1366 x 768 minimum desktop resolution. Support collapsible panels, table column resizing, keyboard navigation, vertical scrolling, and an accessible compact list instead of charts on small windows.

### States and notifications
Use skeleton/loading only for real work, empty states with a clear next action, status badges with definitions, and inline validation. Long imports and reports are cancelable; a failed action preserves the last good revision. No modal spam.
> Wireframe is illustrative only: all data and prices shown in design sketches are synthetic.


## 06 | EXPERIENCE | Visualization specification

**Every chart must answer a question and identify its unit, time basis, dataset, observation date and missing-data behavior. Visual richness is a functional requirement, not an excuse for decorative charts.**


### Chart system
- Historical financials: multi-series lines for trends, grouped bars for periods, common-size stacked bars for statement structure, waterfalls for earnings or cash-flow bridges.
- Banks: loan and deposit mix stacked bars; NPL, coverage, ROE and margin trends; capital headroom and liquidity comparisons with disclosed threshold definitions.
- Valuation: sensitivity matrix with WACC/growth cells, range bars by scenario and method, cash flow forecast line, equity bridge and documented market-price reference.
- Portfolio: NAV and total return line, contribution waterfall, allocation bars, cash/holding exposure, drawdown and benchmark comparison only where aligned.
- Macro: CPI/FX time series, event annotations, nominal versus inflation-adjusted view with methodology, and scenario ranges.
- Screener: sortable table, sector filters, scatterplot for valuation versus profitability and peer percentile bars with complete sample counts.

### Interaction and integrity
Hover shows exact values and input dates. Clicking a chart element opens the underlying records. Zoom, pan, filters, period controls, legend toggles, selected points and export are consistent. Missing observations show gaps, never zeros; non-comparable data are excluded or distinctly marked. Bar charts ordinarily start at zero; broken axes and log scales are explicitly labelled. No misleading 3D charts, unlabeled dual axes or interpolated facts.

### Reproducibility
Store chart configuration and dataset revision with saved research. All charts can export an image plus the plotted CSV dataset. Print layouts must be readable in grayscale, with units and legends visible. Chart rendering must operate from bundled libraries offline.
> QA: for the same selected revision, a chart, table, tooltip, export and report must show identical numerical data.


## 07 | MODULES | M01 - Overview / Command Center

**Purpose: give the owner a truthful picture of what has been researched, what requires attention, and what the portfolio represents as of explicitly selected dates.**


### Screens and controls
- Home: research pipeline (Not started, Collecting, Validating, Analyzing, Thesis, Reviewed), assigned personal tasks and last-active companies.
- Research universe: coverage by sector, outstanding statements, source quality and recent locally imported announcements.
- Portfolio snapshot: value, cash, exposure and return with currency/date and methodology labels. Hide qualified metrics when critical inputs are invalid.
- Health panel: database revision, last successful backup, unresolved critical errors, stale prices and unsourced assumptions; link each status to the affected records.

### Workflow
Start a new company from a global add action; jump to the next unresolved validation; resume a saved scenario; view open thesis review dates. Date and portfolio filters change all affected dashboard widgets. Customize module order and widgets only after baseline screens are stable.

### Visualization
Research coverage bar, completion-stage pipeline, portfolio NAV line, sector allocation bars and a compact validation table. No synthetic numbers in actual user mode; a newly installed empty database shows how to begin. Demo/sample mode is prominently labelled and isolated.

### Data and outputs
From company records, validation results, report status, portfolio snapshots and observations. The command center is a read-model, not the owner of financial facts. Save dashboard filter configuration locally.

### Acceptance gate M01
Dashboard totals match authoritative records; invalid or stale marks are visibly represented; empty database shows valid onboarding; all links open the correct record. Test with 0, 1 and 200 companies; no network access.
> Important: "Ready" means checks passed for the chosen revision, not that the investment is attractive.


## 08 | MODULES | M02 - Companies / Market Universe

**Purpose: maintain a canonical directory of issuers and securities, starting with listed Damascus companies entered from verifiable local documents. Do not bake a potentially outdated issuer list into the software.**


### Entity profile
- Stable internal issuer ID; Arabic/English legal names, aliases, sector, domicile, listing status, fiscal year-end, reporting framework, reporting currency and entity-model type.
- Securities: internal ID, exchange, ticker, share class, optional ISIN, nominal share information, listing dates and corporate-action history. Ticker changes retain identifier history.
- Research profile: business model, segments, ownership/governance notes, subsidiaries, dividends, key risks, management commentary and thesis history.
- Documents: annual/interim statements, announcements, audit reports, management discussion and other issuer records; each linked to the source vault.

### Workspaces
Universe table with search (including Arabic aliases), sector and research-stage filtering, export, tags and watchlist. Company detail opens Overview, Documents, Financials, Valuation, Research and History subviews. A timeline shows reporting periods, disclosure dates, corporate actions and revisions.

### Input and data rules
Issuer IDs and instrument IDs are distinct; a duplicate ticker cannot identify different securities on the same exchange at overlapping effective dates without resolution. Fiscal periods and listing status are dated facts. Retain delisted issuers for historical research; archive rather than hard-delete. Sector assignments are manually sourced and reviewer-confirmed.

### DSE rollout
Create the issuer universe from exchange/issuer disclosure records collected by the owner. Prioritize a small bank pilot and one nonfinancial pilot before full coverage. Track publication date separately from period end and use only information available as of an historical research date.

### Acceptance gate M02
Ticker change retains transaction history; duplicate keys are blocked or require explicit reconciliation; company deletion with references is blocked or archived; Arabic alias search works; timeline and sources survive backup/restore.
> Market universe is user-maintained data, not a claim that the software possesses a current exchange feed.


## 09 | MODULES | M03 - Data Desk / Evidence vault

**Purpose: convert original disclosures into traceable, structured inputs without sacrificing source fidelity. The original source is preserved; mapped values are a separate layer.**


### Source documents
Import local PDF, XLSX, CSV and image files. Store an immutable original (content hash, file size, filename, local managed path, issuer, publication date, period, language, source note). Open attachments locally with a safe viewer. Optional OCR/extraction can propose fields only; every proposed value starts unverified and is reviewed in context.

### Data-entry grid
Side-by-side source preview and mapped financial statement form: original line label, normalized account ID, amount, unit multiplier, currency, period type (annual/interim/YTD), consolidation scope, accounting basis, page/table reference, sign policy and analyst notes. Manual entry is first-class; bulk paste includes preview and mapping confirmation.

### Validation and mapping
A staging area detects duplicate period/account facts, unsupported units, missing currency, inconsistent balance sheet, income subtotals and cash flow bridge, negative or contradictory fields, and missing evidence. Distinguish an explicitly reported zero from unavailable and not applicable. Map aliases to an account taxonomy with mapping versions; do not force unknown accounts into arbitrary categories.

### Commit and revisions
Commit atomically after review; critical errors may save as Draft but cannot qualify results. Restatements create new revisions rather than overwriting old facts. Keep as-reported and latest-restated views. A correction records old/new value, reason, timestamp, source and the affected dependencies.

### Acceptance gate M03
Import malformed CSV, missing columns, duplicates, commas/decimal locales, suspicious formulas and mixed currencies. Preview must prevent corruption. A source change must invalidate dependent analyses; original files remain immutable and exportable.
> A PDF extraction success is not a financial verification; manual review is compulsory before Ready.


## 10 | MODULES | M04 - Financials / Historical analysis

**Purpose: translate standardized nonfinancial statements into understandable, reproducible accounting and performance diagnostics, backed by the source-linked facts.**


### Screens
- Statement viewer: balance sheet, income statement, cash flow, equity changes and notes; yearly/interim periods, common-size and year-over-year modes, reported/restated selection.
- Ratios: liquidity, leverage, operating efficiency, profitability, return measures and cash conversion; definitions, period basis and dependency status available for every metric.
- Working capital: net working capital (current assets minus current liabilities), financing structure view and operating non-cash working capital for valuation; explicitly distinguish these concepts.
- Quality of earnings: profit versus operating cash, unusual items, changes in accruals, segment trends and analyst adjustments with evidence.

### Core calculations
Current ratio = current assets / current liabilities; quick ratio = defined liquid assets / current liabilities. ROE = income attributable to common equity / average comparable common equity. ROA and ROIC definitions must specify numerator, averaging and scope. Gross and operating margins require consistent revenue. Cash conversion cycle uses day count and appropriate average balances; missing purchases or COGS inputs are flagged rather than estimated silently.

### Period integrity
Do not add quarterly balances or mix annual revenue with quarterly assets. Convert YTD flow to standalone period only with aligned predecessor data, documenting derivation. Comparatives must share scope, units and currency basis. Denominator zero, negative or non-comparable values produce a defined N/A or qualified output.

### Visuals and reports
Statement structure stacked bars, earnings-to-cash bridge, DuPont components, working-capital bridge, ratios trend table and peer benchmark comparison. User can export inputs, ratios and source references.

### Acceptance gate M04
Golden equations reconcile statement totals and cash movement; exact edge-case tests cover zero equity, missing flows, mismatched intervals and restatements. Every chart matches the fiscal period selection.
> Unavailable is distinct from zero. Negative equity is a condition to explain, not a number to hide.


## 11 | MODULES | M05 - Financials / Corporate forecasting

**Purpose: create transparent forward scenarios for nonfinancial companies, linked to historical statements and explicit drivers. Forecasts are not facts.**


### Scenario builder
Create named base, adverse, favorable and custom cases with unique revision. Configure historical base year, projection horizon (default five annual periods), revenue by segment or growth, gross/operating margins, tax assumptions, capex, depreciation, working-capital days, debt terms, dividends and manual extraordinary events. Every assumption records value, basis, source or scenario rationale, units and author.

### Three-statement integration
Project revenue and cost structure; compute earnings, operating balance-sheet accounts and changes in working capital; build investing and financing flows; derive ending cash and reconcile the forecast balance sheet. Historical reconciliation must pass before any unqualified forecast status. Explicit funding events, if chosen, enter debt/equity schedule; never use an undisclosed automatic cash or debt plug.

### Sensitivity and diagnostics
Plot revenue, margins, cash, leverage and free cash flow by case. Show forecast reconciliation differences, negative cash warnings, debt maturities, unsustainable margin/growth flags, assumptions outside historical range and terminal-year normalization. When a user needs financing, show the deficit and allow separately documented financing scenario.

### Output and provenance
Save statement outputs, calculations, assumptions, model version, effective date and historical input IDs. A source or formula revision marks derived forecasts stale. Snapshot a completed case into research reports so reopening it is reproducible.

### Acceptance gate M05
Test independent hand-calculated forecast; changes propagate through three statements; history with failed reconciliation blocks Ready; negative projected cash yields visible alert; no hidden financing plug. Case comparison preserves case-specific inputs.
> Default horizons and model choices are proposed engineering defaults, not company-specific forecasts.


## 12 | MODULES | M06 - Banking / Financial profile

**Purpose: analyze banks with a balance-sheet and risk framework suited to financial institutions rather than pretending bank deposits are ordinary corporate trade debt.**


### Bank profile and data mapping
Separate gross loans/financing, allowances, net loans, cash/reserves, securities/investments, other assets, customer deposits, wholesale/interbank funding, other liabilities and equity. Capture interest or financing income/expense, fee income, operating expense, impairment charges and other disclosed income. Regulatory capital, risk-weighted assets, non-performing exposures and liquidity indicators are separate source-linked facts, not guessed from ordinary equity.

### Analytical pillars
- Profitability: net interest or financing margin (defined numerator and average earning assets), ROA, ROE, fee contribution, cost-to-income and trend in impairment expense.
- Asset quality: gross NPL/financing ratio, allowance coverage, loan portfolio concentration, stage/classification if disclosed, risk concentrations and maturity profile.
- Funding and liquidity: customer deposits, loan-to-deposit ratio, deposit mix, concentration and maturity gaps; published liquidity ratios entered with original definitions.
- Capital: reported capital adequacy ratio, Tier 1 or equivalent where applicable, RWA and capital bridge; compare only against documented applicable requirements, never hardcode foreign regulatory thresholds.

### Institution variants
Conventional and Islamic/participation banks may disclose different financing and income structures. Keep raw labels, map only comparable fields, make metric availability explicit. Insurance firms require a separate profile and future method specification, not a forced bank model.

### Evidence
The IMF Financial Soundness Indicators guide provides conceptual definitions [R2]. For a specific bank, its own accounting notes and applicable local regulatory disclosures take precedence. No claims of regulatory certification.

### Acceptance gate M06a
Bank-only KPIs appear only for eligible entities. Unreported RWA, NPL or comparable average assets return N/A; imported capital figures are preserved; denominator scopes and labels are visible.
> Ratios are diagnostic signals. They are never automatic evidence that a bank is safe or investable.


## 13 | MODULES | M06 - Banking / Stress and comparative analysis

**A second banking workspace examines what could change under explicit assumptions. It is an educational scenario engine, not a supervisory capital stress test.**


### Stress scenario design
Input dated base disclosures, projected loan/financing balance, margin or yield change, funding cost, fee income, operating cost, impairment charge, deposit outflow assumptions and optional documented capital actions. Separate reported NPL balances and allowance stock from impairment expense, and maintain roll-forward logic when sufficient data exist. Mark unsupported channels as not modeled.

### Model outputs
Project income, profit, retained earnings and equity under base/adverse/favorable cases. A capital-ratio projection requires eligible capital and a modeled RWA basis; otherwise display a simple equity proxy with explicit label, never present it as a regulatory CAR. Funding pressure is based on explicitly stated liquidity sources and modeled outflows, not a claim of stress solvency.

### Peer comparison
Choose peers by business model, reporting period, accounting basis and metric definition. Show raw value, date, sample size, median/percentile only where comparable, and side-by-side evidence. Distinguish a missing metric from poor performance. Do not mix banking net margin with a manufacturing operating margin in rankings.

### Visual design
Bank dashboard has a capital and asset quality strip, profitability time series, funding structure bars, NPL/coverage trend, scenario comparison and evidence table. Red/amber warnings require text and source context, not arbitrary score colors.

### Analytical judgment
Research report prompts: What drives recurring income? Are profits cash/earnings quality concerns? How strong is funding concentration? How exposed is the institution to FX and credit shocks? What evidence is missing? What would change the thesis?

### Acceptance gate M06b
Test deposit outflow and impairment changes, no double-counted losses, ROE with negative/zero equity, capital missing RWA, non-comparable peer data, unchanged source snapshots and reproducible case exports.
> Capital rules, provisioning definitions and reporting applicability must be verified for each bank and period.


## 14 | MODULES | M07 - Valuation / Corporate equity

**Purpose: provide defensible ranges and assumption transparency, not one deceptively precise target price. Select a method based on business and data quality.**


### DCF workspace
For suitable corporations, forecast unlevered free cash flow = EBIT x (1 - modeled tax rate) + D&A - capex - change in operating net working capital. Discount at a documented WACC with compatible currency, inflation basis, risk and timing. Perpetuity terminal value = next-period sustainable FCFF / (WACC - g), only when WACC exceeds g and assumptions are economically coherent; optional exit multiple is separately justified.

### Equity bridge
Enterprise value plus applicable non-operating assets/cash less debt, minority interests and other claims (as appropriate to model scope) yields common equity value; bridge items are individually exposed with source and no double-counted cash. Divide by positive, dated diluted share count appropriate to the model. Display a dated, currency-aligned market reference only if verified.

### Alternatives and controls
Comparable multiples: P/E, EV/EBITDA, EV/revenue or other suitable metric. Align definitions, periods, enterprise bridge and currencies; negative earnings are N/A for meaningful P/E. Document comparable inclusion/exclusion. Book value or asset-based analysis can be available where appropriate, with explicit limitations.

### Visualization and export
Scenario ranges, two-variable sensitivity heatmap, forecast cash flow, enterprise-to-equity bridge and market price reference with observation date. Sensitivity cells with invalid denominators are hatched/labelled N/A. No false confidence intervals or automated Buy label. User records conclusion, confidence, risks and key assumptions.

### Acceptance gate M07
Known DCF fixture matches independent calculation; WACC <= growth blocked; missing share count blocked; manually entered non-operating item cannot double count; price stale/missing produces qualified comparison. Saved report recreates exactly the selected version.
> A model's sensitivity is part of the output. A one-number valuation without assumptions is incomplete.


## 15 | MODULES | M07 - Valuation / Banks and financial institutions

**Banks generally require equity-focused valuation methods because their operating funding and conventional corporate working capital differ. [R3] The valuation selector must distinguish institution types.**


### Dividend discount model (DDM)
Use a dated, sourced dividend history and explicit forecast dividends per share based on earnings, distribution policy, capital needs and sustainable growth. Discount projected dividends at documented cost of equity; calculate terminal dividend value only for a valid stable-growth case with cost of equity greater than growth. If dividends are absent or irregular, display method limitation and permit alternatives rather than inventing payments.

### Residual income model
Starting book value of common equity plus present value of projected residual income (earnings available to common equity less cost of equity times beginning common book equity). Forecast book value roll-forward with earnings, distributions and material equity adjustments; reconcile share counts and clean-surplus departures. Terminal residual income requires explicit fade/stability assumptions.

### Market comparisons
P/B and P/E with comparable reporting basis, share class, date and book/earnings definitions. Compare profitability, asset quality and capital context alongside multiples; do not infer cheapness from a low P/B alone. DDM and residual-income values may diverge; explain different assumptions.

### Cross-method synthesis
Export method-specific range, data sufficiency, key sensitivities, material risk factors, reference price age and a manually reasoned conclusion. The analyst chooses method weighting or no combined value, documenting why. Do not average incompatible methods by default.

### Acceptance gate M07b
DDM constant-growth fixture, invalid cost-of-equity/growth input, no dividend history, negative book equity and residual income roll-forward tests. Peer P/B on non-comparable periods is flagged. Output must clearly label model type and cost of equity versus WACC.
> No enterprise-FCFF template should be silently applied to a bank; a method can be selected only if eligible or explicitly educational/qualified.


## 16 | MODULES | M08 - Credit / Lending and stress analysis

**Purpose: evaluate borrower repayment capacity through clearly defined cash flows, debt schedules and adverse scenarios. It is not a lending approval system or a substitute for an institution's policy.**


### Loan dossier
Borrower profile, purpose, hypothetical or actual label, currency, principal, draw date, tenor, interest rate basis, amortization, installment frequency, fees, final balloon, collateral notes, seniority and covenant definitions. Build period-by-period opening principal, interest, principal payments and closing balance. One-off refinancing is an explicit scenario, never assumed.

### Credit fundamentals
Analyze liquidity, leverage, interest coverage, working capital, cash generation, earnings quality and debt maturities. DSCR = cash flow available for debt service (CFADS) / scheduled debt service over the same period, with CFADS and debt service definitions exposed. Include both unadjusted and adjusted cases; material addbacks require source, rationale and recurrence assumptions.

### Scenarios and visualizations
Compare base and adverse sales, margin, collection, capex, rates and currency assumptions. Show debt amortization schedule, liquidity runway, debt maturity bars, DSCR path, covenant flags and scenario assumptions. If adverse case holds existing debt service fixed, state why; variable-rate or refinancing effects need their own modeled schedule.

### Judgment and export
Credit memo: business overview, historical record, sources, hypothetical loan terms, repayment analysis, potential mitigating factors, risks, sensitivity, limitations and owner verdict. No automatic approval/decline or unsupported probability of default.

### Acceptance gate M08
Verify amortization with independent fixtures (zero rate, balloon, irregular final payment); prevent negative principal, mismatched CFADS/debt service periods and invalid denominator. Show unadjusted vs adjusted coverage; refinance only when entered. Ensure hypothetical lending label follows all exports.
> Use this module for financial education and transparent comparisons, not to represent an actual bank decision.


## 17 | MODULES | M09 - Screener / Offline market intelligence

**Purpose: compare a manually maintained universe using coherent, dated data. It is not a live feed or real-time screener.**


### Market records
Input/import dated end-of-day or observed quotes, volume, turnover, benchmark index observations and corporate actions. Each observation stores security ID, date/time if available, market/session, currency/denomination, price type, adjusted/unadjusted basis and source. No fabricated trades or automatic forward-filled prices.

### Screening tools
Filter by sector, coverage status, observation age, market cap, earnings, margins, ROE, bank NPL/coverage, valuation ratios, dividend yield or user tags, but expose data availability. Sort raw metrics, define peer sets and optionally construct a documented composite score with transparent weights and handling of missing observations. Ranking is a comparison, never a recommendation.

### Screens and visualization
Universe grid with sortable columns, column chooser and saved filters. Sector peer comparison tables, scatter plots, distribution/percentile summaries with sample counts, watchlists and manually recorded events. Show price freshness and no-volume/illiquidity context; dated price is neither executable quote nor guarantee of realizable value.

### Observation policies
Stale-price threshold is configurable per market/use; marks beyond it remain as historical evidence but qualified. Market cap requires matching share count and price date; split/rights adjustments are applied only from confirmed corporate actions. Show excluded rows and reasons.

### Acceptance gate M09
Filter order and results deterministic; no hidden imputation; duplicate observations require resolution; stale/future-date marks flagged; ranking calculations reproducible with matching filters. Validate import of benchmark and source date. Export includes snapshot date.
> Default market screen: manually verify inputs, then compare, then investigate. No live data or internet needed.


## 18 | MODULES | M10 - Portfolio / Transaction ledger

**Purpose: establish a trustworthy local record of real or simulated cash-equity investing. The ledger, not the dashboard, is the source of truth.**


### Accounts and instruments
Separate actual and demo portfolios. Choose base reporting currency, account identifiers and cost-basis policy (default weighted-average or FIFO with explicit selection); do not change policy silently. Cash shares and ETFs are eligible baseline instruments. CFDs, derivatives, margin and leveraged execution are unsupported; an optional separate statement journal may track broker demo balances with clear label and no commingling.

### Transaction types
Opening cash, deposit, withdrawal, buy, sell, cash dividend, fee, tax, FX conversion, transfer, split and other explicitly supported corporate actions. Each event stores date, security, quantity, price, currency, fee/cost, cash amount, source and note. Post in chronological/effective order; corrections reverse or amend with audit history. Prevent unintended negative cash or unsupported short positions; reconcile broker statements manually.

### Holdings calculation
Rebuild cash balances, units and cost lots from accepted ledger events. Cost basis allocated consistently on disposal, realized and unrealized P&L separately tracked. Cash dividends and internal transactions are not external flows. Value held positions using matching price and FX marks; missing/currently incompatible marks show qualified/partial NAV, never an invented zero. Prevent duplicated security IDs or holdings.

### Visuals
Performance snapshot, allocation and exposure, transaction history, holdings table, contribution and cash balance history. Choose local reporting currency and disclose conversion policy.

### Acceptance gate M10a
Test buy/sell, partial sale, fees, dividends, transfers and split fixtures. Reject unsupported and duplicate transactions; handle same-day sequence deterministically. Reconcile cash and holdings; verify no double counting NAV. Demo data remains isolated from actual portfolios.
> Portfolio record should agree with independently supplied brokerage statements, not automatically assume it is correct.


## 19 | MODULES | M10 - Portfolio / Performance and risk

**Purpose: separate invested capital from investment performance and make every return traceable to dated observations. Time-weighted return methodology follows documented principles [R4], without claiming GIPS compliance.**


### Performance calculations
NAV = cash plus marked holdings less explicitly supported liabilities, translated to the base currency using dated policy. Total P&L reconciles value, external flows and realized/unrealized components. Exact time-weighted return geometrically links subperiod returns between external cash flows when valuations are available. If not, use only a separately labelled approximate method (e.g., Modified Dietz) with dated flows and explicit limitations; otherwise N/A.

### Risk lens
Exposure by issuer, sector, currency and asset class; concentration, largest holdings, cash share, drawdown and volatility only with sufficiently frequent comparable observations. Benchmark requires compatible currency, date and total/price return basis. Never compare a price-only index with total-return portfolio without disclosure.

### Controls
Require matching or explicitly compatible dates across held security marks and currency conversions. Overall warning if any relevant transaction has Review/Unsupported status, duplicate identifiers, missing or stale held-security marks, or inconsistent observation dates. Performance report lists coverage and excluded data, calculation convention and cash-flow handling.

### Visualization
NAV line, cumulative returns with benchmark if comparable, drawdown, contributions, allocation bars and monthly return grid (gaps for uncomputed months). Show dated observation markers; no smoothing that implies missing observations existed.

### Acceptance gate M10b
Fixture verifies exact TWR with deposit, withdrawal and dividend; no-return cash deposit test; benchmark mismatch warning; non-positive NAV and missing valuation return N/A; unsupported ledger row qualifies aggregate performance. Export reproduces calculation inputs and dates.
> Return, liquidity and risk estimates are historical/conditional, not guarantees of future returns.


## 20 | MODULES | M11 - Macro / Currency and economic context

**Purpose: maintain a curated, dated economic research database to interpret company performance and stress assumptions, with special care for changing currency regimes and inflation.**


### Series registry
GDP, CPI, inflation, exchange rates, interest rates, benchmark index, commodity inputs, sector indicators and owner-defined series. Store observation date, release date, unit, frequency, definition, geography, currency/quote direction, source and revision. Allow several FX series with distinct definitions/market contexts; do not silently substitute one for another.

### Currency and denomination
Keep original currency code, unit scale and effective denomination. Store conversion rates with quote direction, date, purpose and provenance. User selects translation policy; distinguish an analytical comparison from accounting translation. Maintain a separate denomination-event table with effective date and verified conversion factor. Never automatically assume today's denomination applies historically.

### Inflation and reporting basis
Display nominal, inflation-adjusted analytical view and issuer-reported restated figures as distinct views. For simple analytical index normalization, restate a comparison amount against a specified compatible price index and base date; label limitations. IAS 29 applies under its stated conditions to hyperinflationary functional currencies [R1]; do not claim a simplified analytical adjustment is a compliant accounting restatement. Preserve issuer-disclosed basis, base period and index. No automatic legal/accounting determination.

### Scenario linkage and visualization
Link explicitly selected FX, inflation, interest or growth sensitivities to corporate/bank scenarios. Plot dated series, publication events, nominal/real comparisons, currency scenarios and a data coverage table; show revision history.

### Acceptance gate M11
Test conversion and inversion, unit scale, old/new denomination mapping, missing rate, mismatched frequency, no index base and revised observation. Imported restatements never overwrite original nominal figures.
> A useful local economic series is curated, cited and dated. It must not be presented as a live feed.


## 21 | MODULES | M12 - Research / Analyst workbench

**Purpose: convert quantitative analysis and qualitative evidence into an accountable, revisitable investment thesis. The analyst owns the final opinion.**


### Research record
Company, instrument, report title, coverage date, relevant statement revisions, price/date/currency, model and case version, author, research status, source links, assumptions, notes, limitations, conclusion and review date. Capture reasons for changing a thesis; keep earlier versions accessible.

### Report templates
Equity research: executive thesis, business overview, industry/market context, accounting quality, financial trends, method selection, valuation range, bull/base/bear scenarios, material risks, catalysts, limitations and analyst conclusion. Bank template adds funding, asset quality and capital. Credit memo uses repayment assessment and modeled loan conditions. Portfolio report uses ledger/mark quality. Macro brief links source series.

### Research decision process
Create a thesis; select supporting and contradicting evidence; record why valuation assumptions are appropriate; note uncertainty and invalidation triggers; optionally label Buy / Hold / Sell / No view as the owner's deliberate judgment. A missing or unresolved critical validation prevents an unqualified Ready report, but draft writing is allowed. No algorithm automatically recommends a transaction.

### Publication
Preview PDF with branded cover, executive summary, charts, tables, exact as-of dates, sources/page references, model version, methodology, evidence appendix and AI-assisted development disclosure. Export CSV/XLSX data snapshots alongside the PDF. Save final report hash and immutable snapshot; revisions create new versions, not silent edits.

### Acceptance gate M12
Rendered report matches selected data snapshot; evidence links and source metadata resolve; draft/warnings visible; PDF opens offline, readable charts and text; past report remains identical after revised facts. User cannot accidentally publish a demo as actual research.
> Reports should stand alone: someone reading them can understand the conclusion and verify the evidence.


## 22 | MODULES | M13 - Academy / Learning architecture

**Purpose: turn the workstation into an accounting and finance learning environment. It must teach concepts at the point of use rather than merely present outputs.**


### Academy home
Learning paths: Accounting foundations, Financial analysis, Financial modeling, Equity valuation, Banking analysis, Credit analysis, Portfolio management, Macroeconomics and Research writing. The owner may add personal university topics and bilingual glossary entries. Do not claim affiliation with or accreditation from external credential programs.

### Contextual learning
Every material metric has a "Learn" action that opens a formula card: definition, equation, numerator/denominator mapping, units, example, interpretation, common errors, sector applicability, limitations and source/reference. Highlight the actual inputs from the company revision and link back to source record without modifying it.

### Lesson anatomy
1. Concept and why it matters. 2. Formula and variable definitions. 3. Worked calculation with clearly synthetic figures. 4. Visualization or statement bridge. 5. Interactive exercise. 6. Feedback explaining reasoning. 7. Transfer task in a real research workspace.

### Learning data
Store content version, concept identifiers, completion, attempt history, confidence, bookmarked lessons, notes and spaced-review dates locally. Keep practice separately from company data. No automatic copying of protected textbook or exam materials; owner may create original notes, exercises and references.

### Visualization
Concept map showing prerequisite relationships, progress by path, exercise feedback and a linked example chart. Avoid deceptive completion metrics: completion is not mastery. Scores indicate exercise performance only.

### Acceptance gate M13a
Every baseline formula registry entry links to an explanatory card; worked examples match engine; lesson runs disconnected; practice actions cannot alter real company records; bookmarks and progress survive restart.
> Learning and analysis reinforce each other. A correct number without understanding is not enough.


## 23 | MODULES | M13 - Academy / Curriculum, assessment and examples

**The first curriculum is designed around the owner's university studies and actual research tasks. Use examples from synthetic datasets, then transfer understanding to verified company disclosures.**


### Curriculum sequence
- Accounting core: equation, classifications, accruals, statement reconciliation, cash flows, retained earnings and reporting periods.
- Financial analysis: working capital concepts, common-size analysis, liquidity, leverage, profitability, cash conversion, DuPont, risk indicators and interpretation.
- Corporate finance: time value of money, NPV, discount rate, scenario forecasting, DCF, valuation bridge and sensitivity.
- Banking and credit: funding models, loan/financing quality, capital and liquidity definitions, loan schedules, CFADS, DSCR and stress scenarios.
- Portfolio and macro: cost basis, external cash flows, return methods, concentration, FX conversion, inflation and evidence quality.
- Research methods: source provenance, comparable selection, assumption justification, counterevidence, uncertainty and professional report writing.

### Example lesson: working capital
Synthetic current assets 200, current liabilities 100: net working capital = 100. If the owner changes current liabilities to 160 it becomes 40. An interactive balance sheet visually partitions long-term and short-term financing. Distinguish operating NWC used in FCFF from the broad accounting measure. A follow-up exercise asks why a long-term debt issue changes financing rather than operating working capital.

### Practice modes
Guided calculation, open numeric answer, scenario challenge, statement reconciliation, flashcard definitions, peer metric selection and report critique. The answer key includes formula and reasoning; tolerances/dates/units explicit; wrong attempts provide explanation and retry. A first-company exercise guides from source entry to a reviewed report.

### Acceptance gate M13b
Check answers and tolerances against independently verified fixtures; ensure all scenario data are labelled synthetic; no answers depend on network; lesson links point to current registry versions with migration for edited content.
> A bilingual terminology add-on is proposed to connect Arabic accounting studies to professional English finance vocabulary.


## 24 | MODULES | M14 - Settings & Data Management

**Purpose: provide reliable ownership of the workspace, reversible maintenance and transparent system status. Every feature remains local.**


### Preferences
Theme, display currency, number formatting, language/locale, time zone, data directory, default scenario horizon, warning policies, cost-basis selection per portfolio, chart/export preferences and backup cadence. Defaults documented with effective dates. Settings changes cannot rewrite historical reports or silently alter an established portfolio policy.

### Data control
Workspace manager creates a new database or opens verified existing one; migration history, database schema version, attachment storage size, storage health and workspace ID appear in diagnostics. Import/export wizard provides preview, mapping profiles, validation errors and rollback. Export CSV/XLSX datasets, JSON manifest, portable backups and selected PDF reports. Avoid exporting secrets or unrelated files.

### Backup and restore
One-click backup captures database snapshot consistent with its attachments and a manifest of hashes, schema version, app version and timestamp. Store scheduled/prune policies locally and allow external USB backup. Restore into isolated temporary workspace, validate files and DB, present summary, require explicit selection before replacement. Existing workspace preserved until verification.

### Audit and diagnostics
View material input changes, assumptions, formula versions, calculation runs, report hashes, validation issues and app errors. Logs should avoid private full document contents or credentials. Diagnostic bundle includes user-selected metadata only; no automatic upload.

### Acceptance gate M14
Backup under active writes uses consistent snapshot; interrupted import rollback; corrupt archive detected; restore tested on fresh installation; failed migration leaves original usable; export opens in standard tools. Preferences persist locally.
> The owner must be able to leave VANGUARD OS with all their data in documented formats.


## 25 | ENGINEERING | Application architecture

**Recommended implementation: cross-platform packaged desktop application with an embedded, local-only interface and a deterministic financial calculation service. This is a proposed technology choice to validate by prototype.**


*See the corresponding diagram in the PDF.*


### Components and dependency direction
Presentation layer owns tabs, charts, inspectors and user actions. Application layer orchestrates use cases and validation. Domain layer contains pure, tested financial functions and policies. Repository layer stores versioned facts, scenarios, ledger events and audit records. Attachment storage keeps source files content-addressed. Reporting and Academy modules consume domain outputs, not UI state.

### Candidate technical stack
Python + PySide6 (Qt widgets or QML) and SQLite are the leading candidate because the app is desktop-first, supports offline bundling, and suits financial computation. Package for Zorin/Linux first, Windows after parity testing. Use local charting (Qt/PyQtGraph or bundled web chart assets if justified), standard spreadsheet/PDF parsers and ReportLab exports. No external runtime web server required.

### Engineering constraints
Pin dependencies, record licenses, bundle fonts and assets, avoid unsupported libraries, and use platform-native file pickers. Evaluate install size, memory, Arabic/RTL and chart interactions in a spike before locking UI framework. Keep domain functions independent of Qt and storage so tests and future interfaces reuse them.
> No implementation exists yet; exact framework and packaging choices are conditional on prototype results.


## 26 | ENGINEERING | Data model and storage contract

**SQLite is the proposed authoritative store. IDs are stable UUIDs or equivalent opaque keys. Amounts use explicit scale/currency and decimal-safe storage; dates use documented formats; every critical relation is integrity-checked.**


### Core entities (logical schema)
- Issuer(id, names, sector, framework, fiscal_end, model_type); Security(id, issuer_id, exchange_id, ticker, share_class, identifiers); IdentifierHistory(effective_from, effective_to).
- Document(id, issuer_id, content_hash, original_name, path, source_note, publication_date); Period(id, issuer_id, start_date, end_date, type, scope, basis); StatementRevision(id, period_id, source_id, revision_no, status).
- AccountDefinition(id, label, taxonomy_version, statement_kind, sign_rule); Fact(id, revision_id, account_id, value, scale, currency, state, source_locator, mapping_version); Observation(id, instrument_or_series_id, date, definition, value, source_id).
- Scenario(id, issuer_id, revision_id, type, horizon, status); Assumption(id, scenario_id, key, value, units, rationale, source_ref); CalcRun(id, model_version, input_snapshot_hash, results, flags).
- Portfolio(id, kind, base_currency, policy); LedgerEvent(id, portfolio_id, security_id, event_type, date, sequence, amount, currency, quantity, source); ValuationMark(id, security_id, date, price, currency, source).
- Thesis(id, issuer_id, as_of_date, revision, conclusion); ReportSnapshot(id, thesis_id, calc_run_ids, file_hash, manifest); Lesson(id, concept_id, content_version); Attempt(id, lesson_id, answer, result); AuditEvent(id, entity_id, action, changes, timestamp).

### Integrity requirements
Foreign keys enabled; uniqueness constraints for source hash, effective identifiers, revision/account/scope facts and accepted transaction idempotency keys. Index issuer/period/source and observation dates. Large PDFs remain in managed file storage, not duplicated in rows. Schema version tracked. Use DB transactions, migrations with tests, and failure recovery.
> Schema is conceptual, not final SQL; design review must resolve exact nullability, constraints, migrations and query patterns.


## 27 | ENGINEERING | Financial engine and formula registry

**Every calculated value is a versioned formula result, with a known set of inputs, state and warnings. Avoid embedding financial formulas in chart components or UI event handlers.**


### Registry and computation contract
Each metric defines stable ID, display names, formula, operand types, units, input account IDs, applicability, period/averaging rules, sign policy, denominator behavior, precision, dependencies, references, formula version and tests. Domain function receives validated inputs plus explicit policy; returns value or N/A, quality status, warnings, input references and calculation ID. Decimal arithmetic for balances, fees and ledger amounts; rate calculations use documented precision and final-display rounding.

### Core fixture examples (synthetic)
- Balance sheet: assets 500; liabilities 300; equity 200; difference 0. Assets 501 with same other values produces a reconciliation error outside tolerance.
- Working capital: 200 - 100 = 100. ROE: net income 30, average common equity 200 = 15%.
- FCFF: EBIT 100, tax 25%, D&A 12, capex 20, change in operating NWC 7 => 60.
- DCF terminal: year-end FCFF 100, g 3%, WACC 10% => next FCFF 103; terminal value 1,471.43 at terminal date, before discounting.
- DSCR: CFADS 120 / debt service 100 = 1.20x. No annual/quarter mixing.
- Portfolio: opening NAV 100, before-deposit NAV 110, deposit 50, ending NAV 176 => two 10% subperiods, linked return 21%.

### Versioning and caching
Deterministic runs record input revision IDs, source hash, formula version, policies, scenario and output hash. Cache keyed by these inputs; changes invalidate dependent caches. On migration, historical snapshots remain reproducible rather than recalculated with new logic in place.
> Calculation accuracy is established by independent fixtures and reconciliation, not by whether the charts look plausible.


## 28 | ENGINEERING | Data quality, comparability and reliability

**Reliability must be visible to the analyst. A number may be syntactically valid but inappropriate for a specific model or date.**


### Record states
Missing (no evidence), Not applicable (documented reason), Entered (manual, not reviewed), Review (warning or incomplete), Verified (source checked), Invalid (critical violation), Superseded (retained for history). Scenario assumptions and derived results are distinct types. No UI may represent Missing as zero or Verified as guaranteed correct.

### Analysis states
Draft: incomplete inputs. Blocked: critical failed checks prevent qualified outputs. Qualified: usable subset with explicit limitations; affected aggregate warnings remain visible. Ready: required inputs verified and checks passed for that model and revision. Stale: upstream inputs or formula versions changed; prior result is historical only. State transitions are deterministic and link to issues.

### Tolerances
Store raw amount scale and source rounding. Reconcile with explicit absolute/relative thresholds justified by reporting precision, show unmatched amount and tolerance. Do not silently force balance. Large differences remain blocked. Maintain configurable rules for derived subtotals where issuer disclosures are rounded or incomplete.

### Avoid false comparability
Check entity scope, fiscal period, accounting basis, currency, denomination, unit, source date, restatements, market date, metric definition and industry eligibility. As-reported and restated records are separately selectable; comparisons document choices. User can override only a permitted warning with reason, never erase evidence or bypass critical invariants.

### Monitoring
Issue list includes severity, affected records, suggested action, detection date, status, resolution evidence and model dependency. Re-run checks from one action; all warnings propagate to relevant charts, reports and portfolio totals.
> A balanced forecast does not prove that the historical starting point is correct. Ready is a data-quality state, not a prediction.


## 29 | ENGINEERING | Offline security and privacy

**Threat model: a personal workstation may experience power interruption, corrupt files, malicious imported documents, accidental deletion, device loss or unauthorized local access. Network-dependent functionality is out of scope.**


### Offline guarantees
Bundle all runtime assets, fonts, docs, chart libraries and dependency binaries. No telemetry, online license checks, remote fonts, external JavaScript, network requests or automatic update checks. Offline launch, learning, analysis, imports, PDF exports and backups are tested with networking disabled. Any future online connector is opt-in separate module, not an implicit dependency.

### Input safety and isolation
Treat documents/spreadsheets as untrusted. Do not execute macros, embedded scripts, external formulas or hyperlinks automatically. Limit file sizes/page counts, validate MIME/extension, sanitize filenames, enforce managed paths and avoid archive traversal. Parse in bounded jobs; optional extraction isolated from trusted workspace. Export spreadsheet text safely to avoid formula injection.

### Local access
Use operating-system filesystem permissions; no secrets required for baseline. Optional app lock is convenience only, not encryption. Offer documented encrypted backup or OS disk encryption as later verified feature; do not claim encryption-at-rest for plain SQLite. Never store broker passwords. Hide private file paths from public exports unless owner selects disclosure.

### Integrity and failure
Use atomic transactions, journal/backups, error boundaries, safe temporary writes with atomic rename, disk-space checks and corruption detection. Hash source documents and report artifacts; hash detects changes, not authenticity. Log technical details locally, with no automatic upload.

### Acceptance
Test offline with network attempts monitored, unsafe import fixtures, crash during save, insufficient disk, path traversal and malformed archives. Verify all failed flows preserve the last valid data.
> Privacy is a product requirement and must not be delegated to a user-facing disclaimer.


## 30 | ENGINEERING | Performance, backups and recovery

**Target the owner's ordinary Linux laptop. Hardware targets below are engineering hypotheses, not benchmark results, and become release gates only after measuring on the target machine.**


### Proposed operating targets
Start from a 4-core class CPU, 8 GB RAM and SSD where available; keep core workflows practical at 4 GB RAM with smaller datasets. Target cold launch under 5 seconds for a modest workspace; normal local navigation under 300 ms after load; single-company recalculation under 2 seconds; typical 20-page PDF export under 30 seconds. Measure with reference datasets, not informal impressions.

### Dataset capacity
Proposed qualification: 200 issuers, 10 annual + 20 interim periods per issuer, 100,000 facts, 20,000 transaction events, 50,000 market/macro observations and a separate document storage budget. Avoid arbitrary template row limits; use paging, indexed queries, incremental recalculation and progressive chart rendering.

### Recovery policy
On each import/migration/export create safe checkpoints as needed. Automatic backup cadence proposed daily on first successful active session, keep 7 daily and 4 weekly backups subject to disk capacity; never delete last known good backup on a failed new one. Use copy to external drive for separation from device loss.

### Recovery objectives
Target restore of a healthy modest workspace within 15 minutes under normal local conditions. Backup timestamp determines maximum unrecoverable work; encourage manual backup after significant research. Verify restore into clean directory, count records/attachments and validate hashes and database integrity before enabling replacement.

### Acceptance
Benchmark on actual target hardware, log device/specs/data sizes and results; test interrupted backup, partial copies, corrupted source, insufficient disk, restart and successful restore. Slow imports have progress and cancel safety.
> Robustness includes graceful degradation and honest performance measurements, not merely a fast demo.


## 31 | ENGINEERING | Testing and quality release gates

**Tests are a deliverable, not an afterthought. Each module has critical-path fixtures, edge-case tests and user-facing acceptance checks. Use synthetic data with known expected outcomes and permitted local sample documents.**


### Test pyramid
- Unit tests: metric/formula, unit conversion, date conventions, ledger math, eligibility, missing and invalid states.
- Integration tests: data import, source lineage, staging/commit, DB constraints, revision invalidation, forecast-to-valuation, ledger-to-performance and report snapshots.
- End-to-end tests: first company workflow, bank analysis, investment thesis, portfolio update, export, backup/restore and offline launch.
- Visual tests: light/dark theme, 1366 x 768 layout, zoom, chart labels, source inspectors, keyboard navigation, grayscale export and Arabic label handling.
- Reliability/security tests: power-loss simulation/transaction interruption, corrupt/malformed input, disk-full, migration rollback, offline monitoring and hostile spreadsheet/archive samples.

### Release gates
G1: clean installation and offline functionality. G2: financial golden fixtures and reconciliations pass. G3: no critical source/ledger/database integrity defects. G4: report snapshots and charts match inputs. G5: backup/restore proven. G6: target-device smoke test. G7: accessibility and layout inspection. G8: docs and known limitations accurate.

### Regression and traceability
Each requirement links to a test ID, owner and status; maintain a matrix in the repository. Record environment, app version, dependency lock, fixture version, test command, results and unresolved findings. Never claim Microsoft Excel testing or a production certification if not performed. Reproduce relevant V2.1 checks independently.
> Release fails if any critical gate fails; lower-severity known issues require explicit acceptance and disclosure.


## 32 | DELIVERY | Development phases and priorities

**Build in incremental vertical slices, not by producing every screen before any module works. Each slice must function offline and leave the workspace in a recoverable state.**


### Phase 0 - Product foundation
Approve document, branding direction, architecture spike and shared data dictionary. Create repository, dependency lock, CI/test harness, local packaging workflow, sample workspace and development docs. Demonstrate navigation, theme, SQLite migration, source import and deterministic calculation.

### Phase 1 - First-company vertical slice
Companies + Data Desk + core Financials + Research skeleton + Academy formula cards. Enter one synthetic issuer and one source-based pilot issuer; reconcile statements, calculate metrics, view charts and generate a draft research PDF. Deliver backup/restore and manual export baseline.

### Phase 2 - Corporate models and valuation
Three-statement forecasting, scenario registry, DCF/sensitivity, comparables, credit schedule and valuation/report integration. Golden fixtures, historical checks and adjustment control.

### Phase 3 - Bank research
Bank taxonomy, profitability/capital/asset quality/funding, sector comparisons, bank stress, DDM/residual earnings and dedicated research template. Pilot a bank with verified source records; unresolved missing disclosure remains visible.

### Phase 4 - Portfolio, macro and screening
Ledger, dated market and FX marks, reconciliation, performance, screening and macro series. Link manual company thesis to portfolio position and research review tasks. No broker connectivity.

### Phase 5 - Full V3.x workstation
Academy expansion, polish, bilingual terminology/RTL readiness, export refinements, packaging for Windows, performance and full acceptance. Future capabilities considered separately: opt-in online data, mobile companion, local model assistance.
> Priorities: source integrity -> working calculations -> reproducible decisions -> visual polish -> optional breadth.


## 33 | DELIVERY | Acceptance walkthrough / First DSE research project

**A real end-to-end use case is the most meaningful demonstration. Actual current listing and financial data must be provided from local, dated primary documents; no real prices are included in this specification.**


### Step 1 - Prepare
Create workspace, confirm base currency/units, take backup, add an issuer/security with sourced metadata and choose Banking or Corporate profile. Add original annual and interim statements from local storage, record dates, scopes and disclosure notes.

### Step 2 - Enter and verify
Map statement lines to standardized categories, preserve original amounts and units, verify source/page location, reconcile income/balance/cash figures, resolve missing and duplicate records. Choose as-reported versus restated period explicitly. Record any unavailable bank risk disclosures as N/A.

### Step 3 - Analyze and value
Review historical ratios, peers and qualitative evidence. For a bank, assess income, asset quality, capital and funding; select DDM/residual income or comparables only if supported. For a corporation, forecast three statements and value with suitable methods. Add named stress scenarios and manual assumptions with rationale.

### Step 4 - Decide and publish
Record evidence for and against the thesis, valuation method limitations, dated reference quote if available, risk and review triggers. Owner selects conclusion or No view. Generate versioned PDF report, export input snapshot, verify displayed chart values and source citations.

### Step 5 - Monitor
If actually buying, manually enter a cash-equity transaction with source; reconcile cash and holdings. Mark positions with dated quotes, update thesis when new disclosure arrives, preserve older report and compare revisions. Perform a backup and test restoration.
> Completion criterion: one defensible issuer dossier from evidence to report with no internet, no unsupported claim of readiness and no invented market data.


## 34 | DELIVERY | Definition of done and project governance

**A mature project is defined by demonstrable quality, documentation and maintainability, not the number of tabs. This document is the baseline mandate, not an assertion that software has already been implemented.**


### Deliverables
- Source repository: modular structure, version tags, dependencies/lockfile, build scripts, licenses, README and setup guide.
- Executable desktop installer/package for supported operating systems, offline assets and sample dataset isolated from actual data.
- Database schema/migrations, data dictionary, source and policy definitions, formula registry, user manual and Academy curriculum.
- Verified tests and result logs, module traceability matrix, known issues, acceptance walkthrough, reproducible exports and recovery instructions.
- Original identity assets, design tokens, UI component specification, examples and PDF report templates; no third-party interface clone.

### Governance process
Owner approves major decisions; every feature request has goal, priority, acceptance and explicit scope. Maintain Architecture Decision Records (ADRs), formula-change log and releases with version number. Separate prototype, verified and released status. Significant financial formulas require independent verification; test users should check data against originals. No changes without migration strategy and regression tests.

### Review checkpoints
Approve first vertical slice before expansion; review sector taxonomy, valuation methods, Arabic localization, data retention and export templates separately. Each phase delivers a usable package and documented limits, not merely a screenshot.

### Final statement
VANGUARD OS will be a personal research and learning institution in software form: a rigorously structured workspace that evolves with the owner's knowledge and research library, with private data, understandable models and human judgment.
> Status: proposed master specification v1.0, 21 December 2026. All target capacities, default policies and implementation choices remain subject to owner approval and measured validation.


## 35 | APPENDIX | Methodology references and decision register

**These references inform selected technical definitions. They do not establish current Syrian accounting/regulatory applicability or certify the future application. Store copies or reference notes locally when lawfully obtained; software runtime never needs the internet.**


### Project inputs
[P1] Owner-approved direction from project discussion: tabs, heavy visualization, Learning Center, local/offline-first, initial DSE research, transparent AI-assisted development.
[P2] VANGUARD V2.1 - Targeted Final Corrections (16 Dec 2026): preserve manual evidence, reconciliation, downside warnings, valuation assumptions, credit unadjusted case, portfolio integrity, educational examples and honest testing disclosures. Excel version remains unchanged.

### External methodology references
[R1] IFRS Foundation, IAS 29 Financial Reporting in Hyperinflationary Economies. <link href="https://www.ifrs.org/issued-standards/list-of-standards/ias-29-financial-reporting-in-hyperinflationary-economies/">IFRS standard overview</link>. Used to distinguish analytical price-index normalization from formal reporting.
[R2] IMF, 2019 Financial Soundness Indicators Compilation Guide. <link href="https://www.imf.org/en/-/media/files/data/2019/2019-fsi-guide.pdf">Compilation guide (PDF)</link>. Conceptual source for banking asset quality and capital definitions.
[R3] Aswath Damodaran, Investment Valuation, chapter on valuing financial service firms. <link href="https://pages.stern.nyu.edu/~adamodar/pdfiles/val3ed/c21.pdf">Chapter (PDF)</link>. Equity-focused bank valuation methods.
[R4] CFA Institute, GIPS Standards Handbook for Asset Owners. <link href="https://www.gipsstandards.org/standards/gips-standards-for-asset-owners/gips-standards-handbook-for-asset-owners/">Handbook</link>. Time-weighted returns and treatment of external cash flows; no GIPS compliance claim.

### Open decisions for owner approval
D01: confirm original VANGUARD OS logo and identity assets. D02: confirm PySide6 prototype vs alternative stack. D03: select initial DSE pilot issuers and acquire documents. D04: confirm cost-basis convention, preferred local currency display, warning thresholds and language priorities. D05: approve phase order and acceptance targets once prototype is benchmarked.
> All examples and mockups are illustrative. No investment recommendation or certification is expressed.