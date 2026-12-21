# Level 08 master prompt — Cash-equity ledger, holdings, marks, return and risk

**Prerequisite:** Level 07 accepted; observations/currency policies available; owner's cost-basis policy resolved.  
**Acceptance IDs:** P08-01, P08-02, P08-03, P08-04, P08-05

> Copy this whole file into your coding agent, or point the agent to this file and explicitly approve the execution step after reviewing the plan.

## Instruction to the coding agent
You are the engineering agent for VANGUARD OS; this is one bounded level, not permission to build the entire app. Read `AGENTS.md`, `CURRENT_STATE.md`, `PLANS.md`, relevant chapters of `docs/MASTER_MANDATE.md`, the acceptance matrix, and relevant supporting contracts. The original PDF is governing. Check git status/current implementation and previous evidence; do not assume completion from a plan.

### A — Preflight and plan (read-only)
Identify the actual repository/platform, prerequisite evidence, affected files/requirements, assumptions, migration/rollback, exact test/build/manual demo commands and decisions needing owner approval. If prerequisites fail, report blocker rather than skipping. Propose a small implementation sequence and stop for approval unless this exact level and plan have already been approved.

### B — Approved execution
Implement only after owner approves this level's bounded plan. Work in small changes with tests and real feedback. Do not install dependencies, commit/push, publish/deploy or use external/private data without separate authorization. Development fixtures must be synthetic. Runtime remains disconnected.

1. Implement actual vs demonstration portfolio separation, base currency, approved per-portfolio lot method (weighted average or FIFO), idempotent event IDs and chronological sequence. Support verified opening cash, deposits/withdrawals, buys/sells, dividends, fees/tax, FX, transfers and supported splits; explicitly reject unsupported CFD/leverage/short events. No automatic broker integration.

2. Rebuild balances/holdings/lot cost basis from ledger, reconcile cash/positions and transactions; reversal/revision trail, no duplicate security holdings. Validate no accidental negative cash/quantity; record unsupported/under-review events as issues, not silently ignore.

3. Use eligible dated price marks and FX observations, live qualification for stale/missing/inconsistent marks, partial NAV clearly labelled or N/A, no assumed zero. Overview guardrail propagates any relevant Review/Unsupported/duplicate mark issue. Expose date/policy, source, currency and actual/demo in exports.

4. Implement exact linked TWR with pre/post external-flow values when sufficiently known; distinguish external deposit/withdrawal from income/trades; use only approved clearly labeled approximate method otherwise or N/A. P&L reconciliation, allocation, concentration, drawdown and benchmark alignment; no fabricated frequent series/volatility.

5. UI holdings/transaction editor with preview and validation, reconciliation screen, NAV/return/allocations, market and FX coverage. Add contextual Academy lessons and portfolio report; prove restore and date-aligned exports. Test synthetic cases only.

### C — Observable acceptance
- [ ] Ledger buy/sell partial cost basis, fees/dividend/split, repeat import/idempotency and separate demo fixtures pass.
- [ ] Unsupported event or stale/duplicate/missing held-security marks qualifies aggregate outputs; no fake NAV.
- [ ] Golden exact TWR including deposit, withdrawal/dividend, and external cash-only case passes; benchmark mismatch warning.
- [ ] Reconciles cash and quantities to synthetic statement; reports preserve model and valuation snapshots.
- [ ] Clean backup/restore of event history and holdings; real workspace inaccessible from tests.

### D — Final evidence and handoff
Run focused and full regression checks and appropriate build/smoke tests. Record exact commands, exit codes, test counts, output files, visual/manual checks, platform, failures and Not run reasons. Map each requirement to evidence and cite key file paths. Update `CURRENT_STATE.md`, `docs/ACCEPTANCE_MATRIX.csv`, approved decisions and a handoff copied from `templates/HANDOFF.md`. Describe a short owner demo, limitations, and next expected level. Request independent read-only review and owner acceptance. Do not mark accepted yourself, start the next level, or make unrelated refactors.
