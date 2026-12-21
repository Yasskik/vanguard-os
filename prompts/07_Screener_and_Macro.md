# Level 07 master prompt — Manual market observations, peer screens, economics and FX

**Prerequisite:** Level 06 accepted, companies/banks verified. No online data source.  
**Acceptance IDs:** P07-01, P07-02, P07-03, P07-04

> Copy this whole file into your coding agent, or point the agent to this file and explicitly approve the execution step after reviewing the plan.

## Instruction to the coding agent
You are the engineering agent for VANGUARD OS; this is one bounded level, not permission to build the entire app. Read `AGENTS.md`, `CURRENT_STATE.md`, `PLANS.md`, relevant chapters of `docs/MASTER_MANDATE.md`, the acceptance matrix, and relevant supporting contracts. The original PDF is governing. Check git status/current implementation and previous evidence; do not assume completion from a plan.

### A — Preflight and plan (read-only)
Identify the actual repository/platform, prerequisite evidence, affected files/requirements, assumptions, migration/rollback, exact test/build/manual demo commands and decisions needing owner approval. If prerequisites fail, report blocker rather than skipping. Propose a small implementation sequence and stop for approval unless this exact level and plan have already been approved.

### B — Approved execution
Implement only after owner approves this level's bounded plan. Work in small changes with tests and real feedback. Do not install dependencies, commit/push, publish/deploy or use external/private data without separate authorization. Development fixtures must be synthetic. Runtime remains disconnected.

1. Build manual/imported market observation registry tied to security stable ID, price type, observation/publication dates, currency/denomination, source, volume/turnover when reported and adjusted basis. Duplicate key handling and corporate action source/date; no invented data or forward-fill. Price freshness configurable; observation and holding valuation distinct.

2. Implement macro series registry: definition/frequency/geography/units, observations/release dates/revisions; multiple FX definitions with direction, purpose, date and source. Explicit currency denomination event mapping, scale; refuse incompatible/missing rate. Analytical CPI normalization separate from issuer-reported restatement, document basis; no compliance claim or current Syrian currency assumption.

3. Build screener table with metric eligibility, comparable peer set filters, date/coverage, sorting, saved watchlists, excluded reasons, sample median/percentile only valid sample; scatter and peer bars. Market cap requires date-aligned shares, price; illiquid/stale marks not executable quotes. Optional composite score only documented weights and missing policy, no recommendation.

4. Add macro visualization, scenario linkage via explicit assumptions, export observations and formula lineage. Test conversion inversion, denomination factors, stale/future/mixed definition, revision and peer exclusions. Use solely synthetic data.

### C — Observable acceptance
- [ ] Observation duplicates reject/resolve, price ages visible, no forward fill; filtering deterministic.
- [ ] FX direction, denomination, index-base and release-date fixtures pass; source original preserved.
- [ ] Bank and corporate peer ratios not silently mixed; sample/exclusion displayed.
- [ ] Chart/export matches records, all functions work disconnected.

### D — Final evidence and handoff
Run focused and full regression checks and appropriate build/smoke tests. Record exact commands, exit codes, test counts, output files, visual/manual checks, platform, failures and Not run reasons. Map each requirement to evidence and cite key file paths. Update `CURRENT_STATE.md`, `docs/ACCEPTANCE_MATRIX.csv`, approved decisions and a handoff copied from `templates/HANDOFF.md`. Describe a short owner demo, limitations, and next expected level. Request independent read-only review and owner acceptance. Do not mark accepted yourself, start the next level, or make unrelated refactors.
