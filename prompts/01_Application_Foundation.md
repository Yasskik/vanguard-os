# Level 01 master prompt — Application shell, persistence and core infrastructure

**Prerequisite:** Level 00 accepted; approved stack/ADR and safe target workspace.  
**Acceptance IDs:** P01-01, P01-02, P01-03, P01-04

> Copy this whole file into your coding agent, or point the agent to this file and explicitly approve the execution step after reviewing the plan.

## Instruction to the coding agent
You are the engineering agent for VANGUARD OS; this is one bounded level, not permission to build the entire app. Read `AGENTS.md`, `CURRENT_STATE.md`, `PLANS.md`, relevant chapters of `docs/MASTER_MANDATE.md`, the acceptance matrix, and relevant supporting contracts. The original PDF is governing. Check git status/current implementation and previous evidence; do not assume completion from a plan.

### A — Preflight and plan (read-only)
Identify the actual repository/platform, prerequisite evidence, affected files/requirements, assumptions, migration/rollback, exact test/build/manual demo commands and decisions needing owner approval. If prerequisites fail, report blocker rather than skipping. Propose a small implementation sequence and stop for approval unless this exact level and plan have already been approved.

### B — Approved execution
Implement only after owner approves this level's bounded plan. Work in small changes with tests and real feedback. Do not install dependencies, commit/push, publish/deploy or use external/private data without separate authorization. Development fixtures must be synthetic. Runtime remains disconnected.

1. Implement minimal package entrypoint and dependency injection/container only as necessary. Create domain/application/repository/UI boundaries; durable schema migration framework and temp test workspace. Parameterize storage path; demo/real workspace separation and sample mode badge. No personal data in repo.

2. Create shell with module tabs, active context (workspace/entity/period/currency/status), keyboard navigation, global search placeholder clearly Planned if not implemented, collapsible panels, design tokens, theme switch persisted locally. Overview initially shows real workspace counts and health, never invented research metrics. Unimplemented tabs disabled or clearly labelled as Planned.

3. Build SQLite repository connection/transaction conventions, explicit foreign key enable+check, migration v1, workspace manifest, audit event skeleton, documented amount type and source placeholder types. Add tests for reopen, constraints, migration failure and atomic rollback. Do not invent all future tables before needed.

4. Create backup/restore foundation with SQLite snapshot, minimal referenced manifest, staged validation before switching. Test corrupt archive and failed restore; extend attachment handling in next level. Use OS data directories, not install path.

5. Add setup/test/lint/build commands chosen in ADR; dependency pin/lock and asset packaging. Add minimal CLI or diagnostic command to show DB/schema/workspace health without leaking sensitive records.

### C — Observable acceptance
- [ ] Offline shell starts from clean install or dev build; real controls and mode labels, light/dark and keyboard inspected.
- [ ] DB persists after restart, FK constraint enforced, duplicate/invalid action rejected, interrupted migration leaves original usable.
- [ ] Backup can restore a disposable workspace; failed restore does not replace existing DB.
- [ ] Full suite and visual evidence; level does not create fake financial dashboard or internet integration.

### D — Final evidence and handoff
Run focused and full regression checks and appropriate build/smoke tests. Record exact commands, exit codes, test counts, output files, visual/manual checks, platform, failures and Not run reasons. Map each requirement to evidence and cite key file paths. Update `CURRENT_STATE.md`, `docs/ACCEPTANCE_MATRIX.csv`, approved decisions and a handoff copied from `templates/HANDOFF.md`. Describe a short owner demo, limitations, and next expected level. Request independent read-only review and owner acceptance. Do not mark accepted yourself, start the next level, or make unrelated refactors.
