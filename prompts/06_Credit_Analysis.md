# Level 06 master prompt — Credit analysis and debt service scenario engine

**Prerequisite:** Level 05 accepted; forecast/source rules available. Uses earlier mandate Phase 2 scope.  
**Acceptance IDs:** P06-01, P06-02, P06-03

> Copy this whole file into your coding agent, or point the agent to this file and explicitly approve the execution step after reviewing the plan.

## Instruction to the coding agent
You are the engineering agent for VANGUARD OS; this is one bounded level, not permission to build the entire app. Read `AGENTS.md`, `CURRENT_STATE.md`, `PLANS.md`, relevant chapters of `docs/MASTER_MANDATE.md`, the acceptance matrix, and relevant supporting contracts. The original PDF is governing. Check git status/current implementation and previous evidence; do not assume completion from a plan.

### A — Preflight and plan (read-only)
Identify the actual repository/platform, prerequisite evidence, affected files/requirements, assumptions, migration/rollback, exact test/build/manual demo commands and decisions needing owner approval. If prerequisites fail, report blocker rather than skipping. Propose a small implementation sequence and stop for approval unless this exact level and plan have already been approved.

### B — Approved execution
Implement only after owner approves this level's bounded plan. Work in small changes with tests and real feedback. Do not install dependencies, commit/push, publish/deploy or use external/private data without separate authorization. Development fixtures must be synthetic. Runtime remains disconnected.

1. Implement borrower dossier with hypothetical/actual label; debt terms, principal, draw/maturity, currency, rate basis, amortization, installment frequency, fees, balloon and source/rationale. Define day count/timing and interest convention. Test opening/interest/principal/closing balances and final rounding.

2. Build loan schedule UI and sourcing/validation, explicit separate refinancing scenario, CFADS definition and unadjusted/adjusted DSCR side-by-side. Adjustment with material rationale/source or clear scenario label; period alignment and zero debt service N/A. Adverse case fixed debt service explicitly assumption; variable rate/refinance requires modeled schedule.

3. Add borrower credit metrics and cash/maturity visualization, adverse scenario and covenant flag only for user-defined verified threshold; no automatic lender approval or probability of default. Explain methodology via Learn cards and generate credit memo export with hypothetical warning.

### C — Observable acceptance
- [ ] Independent amortization fixtures include zero rate, balloon, irregular final payment and refinance only when entered.
- [ ] Golden DSCR fixture, mismatched period/zero denominator blocked or N/A; adjustment trace and both cases shown.
- [ ] Memo includes source, scenario, limitations and user judgment; no unverified lending recommendation.

### D — Final evidence and handoff
Run focused and full regression checks and appropriate build/smoke tests. Record exact commands, exit codes, test counts, output files, visual/manual checks, platform, failures and Not run reasons. Map each requirement to evidence and cite key file paths. Update `CURRENT_STATE.md`, `docs/ACCEPTANCE_MATRIX.csv`, approved decisions and a handoff copied from `templates/HANDOFF.md`. Describe a short owner demo, limitations, and next expected level. Request independent read-only review and owner acceptance. Do not mark accepted yourself, start the next level, or make unrelated refactors.
