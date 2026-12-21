# Level 03 master prompt — Historical financial analysis, contextual Academy and first research report

**Prerequisite:** Level 02 accepted; source-linked validated revisions exist.  
**Acceptance IDs:** P03-01, P03-02, P03-03, P03-04

> Copy this whole file into your coding agent, or point the agent to this file and explicitly approve the execution step after reviewing the plan.

## Instruction to the coding agent
You are the engineering agent for VANGUARD OS; this is one bounded level, not permission to build the entire app. Read `AGENTS.md`, `CURRENT_STATE.md`, `PLANS.md`, relevant chapters of `docs/MASTER_MANDATE.md`, the acceptance matrix, and relevant supporting contracts. The original PDF is governing. Check git status/current implementation and previous evidence; do not assume completion from a plan.

### A — Preflight and plan (read-only)
Identify the actual repository/platform, prerequisite evidence, affected files/requirements, assumptions, migration/rollback, exact test/build/manual demo commands and decisions needing owner approval. If prerequisites fail, report blocker rather than skipping. Propose a small implementation sequence and stop for approval unless this exact level and plan have already been approved.

### B — Approved execution
Implement only after owner approves this level's bounded plan. Work in small changes with tests and real feedback. Do not install dependencies, commit/push, publish/deploy or use external/private data without separate authorization. Development fixtures must be synthetic. Runtime remains disconnected.

1. Implement financial formula registry and typed result with inputs, version, status and warnings. Define independent fixtures and eligibility for corporate balance sheet, income, cash flow, common size, growth, NWC, current/quick ratio, ROA/ROE, leverage and selected margins; use FINANCIAL_ENGINE_CONTRACT. Approve denominator/period policies; no mixing current-year flow with unmatched opening balances.

2. Build Historical Financials tabs: source-linked statements, period and as-reported/restated mode, ratio cards, table, historical trend, working-capital bridge and profit-to-cash bridge where supported. Same query/result feeds chart, tooltip, export and report. N/A gaps and date/units visible.

3. Build Academy MVP: Learn action per implemented metric with definition, equation, exact operand references and synthetic worked example; exercises and feedback separate from data, local progress. Explain working capital (broad vs operating).

4. Build Research MVP: create draft dossier with thesis, evidence/source citations, limitations and selected financial revision. Local branded A4 PDF with actual values, source page/date, model version, quality state and immutable artifact manifest. No auto investment recommendation. Verify PDF rendering, table alignment and chart values.

5. Run a synthetic first-company walkthrough from import -> validation -> analyze -> Learn -> draft report -> snapshot -> restore. Owner optionally pilots with local actual documents outside repo. No forecast, DCF or bank metric production yet.

### C — Observable acceptance
- [ ] Golden statement/ratio examples pass; failed input blocks Ready; missing/zero/negative denom and period scope edge cases.
- [ ] Chart/report/table numeric identity demonstrated with selected revision; stale results labelled after source update.
- [ ] PDF opens offline and immutable old report survives correction; manual thesis, not algorithm verdict.
- [ ] Academy exercise/progress isolated from real data; full first issuer walkthrough and restore.

### D — Final evidence and handoff
Run focused and full regression checks and appropriate build/smoke tests. Record exact commands, exit codes, test counts, output files, visual/manual checks, platform, failures and Not run reasons. Map each requirement to evidence and cite key file paths. Update `CURRENT_STATE.md`, `docs/ACCEPTANCE_MATRIX.csv`, approved decisions and a handoff copied from `templates/HANDOFF.md`. Describe a short owner demo, limitations, and next expected level. Request independent read-only review and owner acceptance. Do not mark accepted yourself, start the next level, or make unrelated refactors.
