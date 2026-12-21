# Level 05 master prompt — Bank-specific data, research, stress and equity valuation

**Prerequisite:** Level 04 accepted; registry and shared valuation infrastructure exist.  
**Acceptance IDs:** P05-01, P05-02, P05-03, P05-04

> Copy this whole file into your coding agent, or point the agent to this file and explicitly approve the execution step after reviewing the plan.

## Instruction to the coding agent
You are the engineering agent for VANGUARD OS; this is one bounded level, not permission to build the entire app. Read `AGENTS.md`, `CURRENT_STATE.md`, `PLANS.md`, relevant chapters of `docs/MASTER_MANDATE.md`, the acceptance matrix, and relevant supporting contracts. The original PDF is governing. Check git status/current implementation and previous evidence; do not assume completion from a plan.

### A — Preflight and plan (read-only)
Identify the actual repository/platform, prerequisite evidence, affected files/requirements, assumptions, migration/rollback, exact test/build/manual demo commands and decisions needing owner approval. If prerequisites fail, report blocker rather than skipping. Propose a small implementation sequence and stop for approval unless this exact level and plan have already been approved.

### B — Approved execution
Implement only after owner approves this level's bounded plan. Work in small changes with tests and real feedback. Do not install dependencies, commit/push, publish/deploy or use external/private data without separate authorization. Development fixtures must be synthetic. Runtime remains disconnected.

1. Read banking mandate sections 12–15 and sourcebook IMF/Damodaran. Define conventional bank taxonomy and explicit institution variants; preserve raw financing labels. Implement gross/net loans, allowances, deposits, earning assets, income/expense, regulatory capital and RWA as separate facts. Do not fabricate unavailable metrics or imply Islamic finance fields are equivalent without mapping evidence.

2. Implement banking registry: NIM/financing margin as defined, ROA, ROE, cost-to-income, NPL ratio, coverage, loan/deposit, published capital/eligible capital and RWA, funding mix and liquidity disclosures. No hardcoded foreign prudential thresholds. Dates, definitions, averages, annualization and evidence exposed.

3. Build bank workspace with income trend, asset quality, funding structure, capital disclosure and qualitative findings; bank-only KPI eligibility and unavailable state. Add educational stress scenarios for impairment charge, margins/funding cost, deposits/outflows and projected equity. Regulatory ratio forecast only with valid eligible capital/RWA methodology. Avoid double-counted losses and label incomplete channels.

4. Implement bank DDM and residual income models with documented dividend forecast, distribution/capital needs, cost of equity, book equity rollforward and clean-surplus exceptions. P/B and P/E comparables only when periods/definitions align. Do not route bank into corporate FCFF by default.

5. Add bank report template, source-linked evidence, strengths/risks and owner judgment; integrate contextual Academy lesson. Demonstrate using synthetic bank fixture; actual DSE pilot owner enters verified reports locally.

### C — Observable acceptance
- [ ] Missing RWA/NPL/source yields N/A, not estimated CAR; reported metrics retain original scope.
- [ ] Golden NPL, coverage, CAR, NIM, DDM and residual income fixtures; invalid g/Ke and negative/zero equity behavior tested.
- [ ] Stress scenario reconciles income/equity, no double count, unsupported capital forecast clearly marked.
- [ ] Bank-specific workspace/report/version snapshots; corporate method eligibility enforced.

### D — Final evidence and handoff
Run focused and full regression checks and appropriate build/smoke tests. Record exact commands, exit codes, test counts, output files, visual/manual checks, platform, failures and Not run reasons. Map each requirement to evidence and cite key file paths. Update `CURRENT_STATE.md`, `docs/ACCEPTANCE_MATRIX.csv`, approved decisions and a handoff copied from `templates/HANDOFF.md`. Describe a short owner demo, limitations, and next expected level. Request independent read-only review and owner acceptance. Do not mark accepted yourself, start the next level, or make unrelated refactors.
