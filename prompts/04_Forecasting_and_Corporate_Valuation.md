# Level 04 master prompt — Three-statement forecast, scenario and corporate valuation

**Prerequisite:** Level 03 accepted; financial registry and first dossier reliable.  
**Acceptance IDs:** P04-01, P04-02, P04-03, P04-04

> Copy this whole file into your coding agent, or point the agent to this file and explicitly approve the execution step after reviewing the plan.

## Instruction to the coding agent
You are the engineering agent for VANGUARD OS; this is one bounded level, not permission to build the entire app. Read `AGENTS.md`, `CURRENT_STATE.md`, `PLANS.md`, relevant chapters of `docs/MASTER_MANDATE.md`, the acceptance matrix, and relevant supporting contracts. The original PDF is governing. Check git status/current implementation and previous evidence; do not assume completion from a plan.

### A — Preflight and plan (read-only)
Identify the actual repository/platform, prerequisite evidence, affected files/requirements, assumptions, migration/rollback, exact test/build/manual demo commands and decisions needing owner approval. If prerequisites fail, report blocker rather than skipping. Propose a small implementation sequence and stop for approval unless this exact level and plan have already been approved.

### B — Approved execution
Implement only after owner approves this level's bounded plan. Work in small changes with tests and real feedback. Do not install dependencies, commit/push, publish/deploy or use external/private data without separate authorization. Development fixtures must be synthetic. Runtime remains disconnected.

1. Implement scenario registry for named base/adverse/favorable/custom, revisioned assumptions with rationale/source, historical input IDs. Forecast revenue/expenses, tax, balance sheet and cash flow, capex/depreciation, operating working capital, explicitly modeled debt/financing and dividends. Historical check gate; reconcile every period. Negative cash warning; never undisclosed automatic financing plug.

2. Implement FCFF and DCF with time convention, WACC + terminal growth duration and terminal normalization policy, validity WACC>g, compatible nominal/real and currency basis. Enterprise-to-equity bridge exposes independent nonoperating assets/cash, debt and relevant claims; prevent double-count. Positive dated share count required. Comparable multiples with eligibility and missing/negative denominator rules; price reference dated explicitly.

3. Build assumption editor, forecast table/chart, cash warnings, scenario comparison, input inspector, sensitivity heatmap with invalid parameter cells, EV/equity bridge and range display. No automatic Buy/Hold/Sell; valuation is conditional, not price feed.

4. Version calculation runs with deterministic hashes, invalidation and report snapshot. Academy formula cards and fixtures for FCFF, DCF, invalid terminal, unsupported comparisons; export result and input trace.

5. Verify historical-to-forecast-to-valuation end-to-end including failed history, negative cash, stale result from assumption edit, explicit financing and missing market quote.

### C — Observable acceptance
- [ ] Forecast fully balances on fixture; history mismatch blocks Ready, funding deficit visible; no hidden plug.
- [ ] Golden FCFF/DCF/terminal fixtures and independent equity bridge math; WACC <= g, missing/zero shares blocked.
- [ ] Sensitivity cell matches rerunning same inputs, no imputed invalid cells, report preserves assumptions and dates.
- [ ] Prior report snapshot remains unchanged after model/source updates.

### D — Final evidence and handoff
Run focused and full regression checks and appropriate build/smoke tests. Record exact commands, exit codes, test counts, output files, visual/manual checks, platform, failures and Not run reasons. Map each requirement to evidence and cite key file paths. Update `CURRENT_STATE.md`, `docs/ACCEPTANCE_MATRIX.csv`, approved decisions and a handoff copied from `templates/HANDOFF.md`. Describe a short owner demo, limitations, and next expected level. Request independent read-only review and owner acceptance. Do not mark accepted yourself, start the next level, or make unrelated refactors.
