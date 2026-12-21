# Level 00 master prompt — Discovery and architecture spike

**Prerequisite:** No accepted predecessor; establish facts, do not implement production code.  
**Acceptance IDs:** P00-01, P00-02, P00-03

> Copy this whole file into your coding agent, or point the agent to this file and explicitly approve the execution step after reviewing the plan.

## Instruction to the coding agent
You are the engineering agent for VANGUARD OS; this is one bounded level, not permission to build the entire app. Read `AGENTS.md`, `CURRENT_STATE.md`, `PLANS.md`, relevant chapters of `docs/MASTER_MANDATE.md`, the acceptance matrix, and relevant supporting contracts. The original PDF is governing. Check git status/current implementation and previous evidence; do not assume completion from a plan.

### A — Preflight and plan (read-only)
Identify the actual repository/platform, prerequisite evidence, affected files/requirements, assumptions, migration/rollback, exact test/build/manual demo commands and decisions needing owner approval. If prerequisites fail, report blocker rather than skipping. Propose a small implementation sequence and stop for approval unless this exact level and plan have already been approved.

### B — Approved execution
Implement only after owner approves this level's bounded plan. Work in small changes with tests and real feedback. Do not install dependencies, commit/push, publish/deploy or use external/private data without separate authorization. Development fixtures must be synthetic. Runtime remains disconnected.

1. Read the mandate sections 01–06, 25–35, OPEN_DECISIONS, ARCHITECTURE_CONTRACT, SECURITY and SOURCEBOOK. Determine host OS, available Python/tooling, target device info if the owner supplies it, repository state and network/dependency restrictions. Do not query or expose personal data.

2. Propose a modular desktop monolith and dependency map. Evaluate PySide6 Widgets vs QML using chart interaction, keyboard accessibility, font/Arabic support, packaging and lightweight operation. Consider alternatives only if a real blocker warrants one. Suggest exact dependency lock procedure, license review, repository layout, tests and reproducible commands.

3. After explicit approval, create an isolated disposable spike: local window/tabs, data grid and single chart, source inspector, light/dark theme, sample Arabic label, SQLite create/transaction and snapshot/restore. Package a minimal executable if authorized tooling permits; demonstrate offline launch. Record exact version, commands, timing, memory, package size and known limits. If no target-device access, mark benchmark Not run.

4. Prepare ADR(s), proposed actual file layout, migration strategy, precision/storage policy, approved tooling and first vertical slice implementation plan. Resolve or list owner decisions; keep experimental code separate unless later reviewed.

### C — Observable acceptance
- [ ] Architecture ADR includes alternatives and evidence; no unsupported exact performance claims.
- [ ] Spike works offline and prints/records environment; any build/download permission clearly handled.
- [ ] Repo conventions and approved commands recorded in AGENTS.md only with owner approval; initial status updated.
- [ ] Do not implement every tab or any financial engine in this level.

### D — Final evidence and handoff
Run focused and full regression checks and appropriate build/smoke tests. Record exact commands, exit codes, test counts, output files, visual/manual checks, platform, failures and Not run reasons. Map each requirement to evidence and cite key file paths. Update `CURRENT_STATE.md`, `docs/ACCEPTANCE_MATRIX.csv`, approved decisions and a handoff copied from `templates/HANDOFF.md`. Describe a short owner demo, limitations, and next expected level. Request independent read-only review and owner acceptance. Do not mark accepted yourself, start the next level, or make unrelated refactors.
