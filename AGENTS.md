# VANGUARD OS — repository instructions

## Mission and governing documents
Build a private, local-first, offline-only financial research workstation. DSE company research and academic learning are first use cases. Read `CURRENT_STATE.md`, `PLANS.md`, the current level prompt, and relevant sections of `docs/MASTER_MANDATE.md` before work. The original mandate PDF is governing; documented owner-approved ADRs may amend it. Do not edit the mandate or approve your own decisions.

## Execution rules
- Work only on the current owner-approved level. Inspect repo state first. For substantive work submit a bounded plan, exact deliverables, verification commands, assumptions and unresolved decisions; wait for approval before implementation if not explicitly approved.
- Implement end-to-end slices, not disconnected mockups. Test failing behavior then fix where practical. Run focused tests, regression suite and build; record real results or explicit Not run reasons. Never fabricate output, skip failing tests, weaken assertions, or mark incomplete screens as complete.
- Preserve user work. Do not overwrite unrelated changes, reset/clean destructively, delete live data, install external dependencies, upload data, commit/push, publish or deploy without appropriate owner authorization. Use a disposable workspace for experiments. Never edit real portfolio/issuer files during tests.
- Stay local/offline at runtime: no HTTP, CDNs, auth, broker connections, telemetry, external inference or auto-updates. Build-time downloads are separate and require approval. All assets and dependencies needed at runtime must be packaged.
- Keep a modular monolith, pure financial domain independent of UI/database, repository/use-case boundaries, transactional persistence and versioned migrations. Avoid premature abstraction, microservices or framework switches. Consult the approved ADR for stack.
- Use Decimal or explicitly documented scaled integers for money/quantity; no binary float in ledger or authoritative accounting. Preserve source, amount unit, currency, dates, period type, scope and restatements. Missing != zero. No hidden balancing plug, silent FX conversion, guessed risk ratios or automated Buy/Sell decision.
- Calculation outputs include model/formula version, input lineage, quality status and warnings. Critical failures block Ready; stale data invalidates derived work. Keep reports immutable snapshots, not living links to mutable data. Never claim formal accounting/regulatory/GIPS compliance.
- Treat files as hostile; bound parsing, block macro/script execution, path traversal and formulas from untrusted exports. Restore to staging, verify database and attachment manifest before replacement. Never log private financial content unnecessarily.
- UI follows `docs/DESIGN_SYSTEM.md`; every chart matches authoritative data, source date and unit, no invented points. Planned/blocked/empty/demo states are honest. Use original branding; no copy of an existing product.
- Use clear names, type hints for public APIs, structured errors, deterministic fixtures, lint/format and type checks selected in Phase 0. No huge dependencies without justification, license review and approval.
- At phase close update `CURRENT_STATE.md`, test traceability, ADR log and handoff; report code paths changed, observed evidence, limitations and remaining risks. Stop; do not begin the next level.

## Canonical workflow documents
`docs/ARCHITECTURE_CONTRACT.md`, `docs/FINANCIAL_ENGINE_CONTRACT.md`, `docs/DESIGN_SYSTEM.md`, `docs/SECURITY.md`, `docs/ACCEPTANCE_MATRIX.csv`, `docs/RELEASE_GATE.md`, `docs/OPEN_DECISIONS.md`, `fixtures/golden_cases.json`. Read only relevant ones for current work. If evidence contradicts an assumption, document and ask rather than invent.
