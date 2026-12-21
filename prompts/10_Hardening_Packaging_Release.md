# Level 10 master prompt — Reliability, secure offline packaging and owner acceptance

**Prerequisite:** Levels 00–09 accepted or explicitly deferred from declared scope; no critical open issues.  
**Acceptance IDs:** P10-01, P10-02, P10-03, P10-04, P10-05

> Copy this whole file into your coding agent, or point the agent to this file and explicitly approve the execution step after reviewing the plan.

## Instruction to the coding agent
You are the engineering agent for VANGUARD OS; this is one bounded level, not permission to build the entire app. Read `AGENTS.md`, `CURRENT_STATE.md`, `PLANS.md`, relevant chapters of `docs/MASTER_MANDATE.md`, the acceptance matrix, and relevant supporting contracts. The original PDF is governing. Check git status/current implementation and previous evidence; do not assume completion from a plan.

### A — Preflight and plan (read-only)
Identify the actual repository/platform, prerequisite evidence, affected files/requirements, assumptions, migration/rollback, exact test/build/manual demo commands and decisions needing owner approval. If prerequisites fail, report blocker rather than skipping. Propose a small implementation sequence and stop for approval unless this exact level and plan have already been approved.

### B — Approved execution
Implement only after owner approves this level's bounded plan. Work in small changes with tests and real feedback. Do not install dependencies, commit/push, publish/deploy or use external/private data without separate authorization. Development fixtures must be synthetic. Runtime remains disconnected.

1. Audit repo against mandate, all acceptance IDs and module boundaries. Independent review of formula registry, data provenance, ledger and backup. Explicitly list not-implemented items; no pretend completion. Repair reproduced defects with regression tests only, maintain approved scope.

2. Run full release-gate tests: offline target install, dependency lock/asset bundle, no runtime network attempts in observed scope, hostile imports and safe exports, failed migration/transaction, interrupted write or disk limit, DB/attachment integrity, corrupt archive rejection, fresh restore, real/demo separation. No destructive tests on live workspace.

3. Measure approved performance/capacity on actual target hardware (cold launch, navigation, recalc, PDF export, restore); record dataset, versions and measurement method. If Windows packaging unavailable, deliver Linux only and mark Windows NOT RUN. Validate screenshots at target dimensions, charts, PDF and all actual interactions.

4. Package standalone offline release, checksums, source commit, dependency inventory/licenses, installation/uninstall/update instructions, user and recovery guide, data dictionary/formula methodology, backup/restore test evidence, known issues and AI-assisted development disclosure. No auto-update; no real user data embedded.

5. Perform owner demo: import/synthetic company analysis -> bank -> macro/screener -> portfolio -> report -> Academy -> backup/restore; owner tests real local DSE dossier separately. Independent read-only review and final checklist. Request explicit acceptance before tagging/committing/publishing.

### C — Observable acceptance
- [ ] Clean offline install on observed platform, reproducible artifact/hash and exact evidence.
- [ ] Zero critical financial/data/security/recovery issues in tested scope; passed/failed/not run trace matrix honest.
- [ ] Performance benchmarks and limitations recorded; unsupported platform not claimed.
- [ ] Actual PDF/visual review and full synthetic walkthrough plus fresh restore observed.
- [ ] Release docs, source/build/version and known issues complete; owner approves before tag/publish.

### D — Final evidence and handoff
Run focused and full regression checks and appropriate build/smoke tests. Record exact commands, exit codes, test counts, output files, visual/manual checks, platform, failures and Not run reasons. Map each requirement to evidence and cite key file paths. Update `CURRENT_STATE.md`, `docs/ACCEPTANCE_MATRIX.csv`, approved decisions and a handoff copied from `templates/HANDOFF.md`. Describe a short owner demo, limitations, and next expected level. Request independent read-only review and owner acceptance. Do not mark accepted yourself, start the next level, or make unrelated refactors.
