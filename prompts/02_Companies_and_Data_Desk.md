# Level 02 master prompt — Company registry, evidence vault and statement import

**Prerequisite:** Level 01 accepted; workspace, migrations, backup and domain boundaries exist.  
**Acceptance IDs:** P02-01, P02-02, P02-03, P02-04, P02-05

> Copy this whole file into your coding agent, or point the agent to this file and explicitly approve the execution step after reviewing the plan.

## Instruction to the coding agent
You are the engineering agent for VANGUARD OS; this is one bounded level, not permission to build the entire app. Read `AGENTS.md`, `CURRENT_STATE.md`, `PLANS.md`, relevant chapters of `docs/MASTER_MANDATE.md`, the acceptance matrix, and relevant supporting contracts. The original PDF is governing. Check git status/current implementation and previous evidence; do not assume completion from a plan.

### A — Preflight and plan (read-only)
Identify the actual repository/platform, prerequisite evidence, affected files/requirements, assumptions, migration/rollback, exact test/build/manual demo commands and decisions needing owner approval. If prerequisites fail, report blocker rather than skipping. Propose a small implementation sequence and stop for approval unless this exact level and plan have already been approved.

### B — Approved execution
Implement only after owner approves this level's bounded plan. Work in small changes with tests and real feedback. Do not install dependencies, commit/push, publish/deploy or use external/private data without separate authorization. Development fixtures must be synthetic. Runtime remains disconnected.

1. Implement stable Issuer and Security records, aliases, sector/model type, exchange/ticker effective identifiers, fiscal year and currency/basis; search including Arabic aliases, profile/detail timeline, watchlist shell if useful. Reject overlapping duplicates; allow archive preserving references.

2. Build evidence vault with local PDF/XLSX/CSV/image originals (allowlisted types and bounded safe handling); hash content, managed path independent of original name, metadata and source/page locator. A safe local PDF preview is preferable; never run macros or auto-click embedded links. If OCR/extraction not reliable, explicitly defer and support manual entry.

3. Add account taxonomy and source-linked statement revision editor: raw label, normalized account, amount string, scale, currency/denomination, reporting dates/type, basis/scope, source and verification state. Import staged CSV/XLSX preview, columns/mapping and validation; cached formulas labelled/rejected per policy. User approves commit; critical errors save Draft but not Ready. Preserve explicit zero vs missing.

4. Implement asset/liability/equity and cash-flow reconciliation fixtures and mismatch/tolerance policy. Material corrections create a revision with reason, preserve old facts; downstream status hooks invalidate affected calculations. Add source inspector with direct record lookup.

5. Extend backup manifest to immutable document bytes and source links; verify restore in new workspace. Include safe export of mapped facts and original source references. Use synthetic issuer sample only, not current DSE listings.

### C — Observable acceptance
- [ ] Ticker rename and archive preserve stable security; duplicate effective ticker fails.
- [ ] Import/commit, cancel, malformed, mixed units, failed reconciliation, unsupported formulas, zero vs missing tested.
- [ ] Each committed fact traces to source; hash and revision retained through correction/restart.
- [ ] Backup with attachment restores; missing/corrupt attachment rejected; source integrity and workspace safety observed.

### D — Final evidence and handoff
Run focused and full regression checks and appropriate build/smoke tests. Record exact commands, exit codes, test counts, output files, visual/manual checks, platform, failures and Not run reasons. Map each requirement to evidence and cite key file paths. Update `CURRENT_STATE.md`, `docs/ACCEPTANCE_MATRIX.csv`, approved decisions and a handoff copied from `templates/HANDOFF.md`. Describe a short owner demo, limitations, and next expected level. Request independent read-only review and owner acceptance. Do not mark accepted yourself, start the next level, or make unrelated refactors.
