# Architecture and data contract (candidate; Level 00 decision required)

## Proposed modular monolith
Prefer Python with PySide6 (Qt Widgets vs QML evaluated by spike), local SQLite, packaged chart components, PDF export (ReportLab candidate), CSV/XLSX importer/exporter. Linux/Zorin is first target; Windows packaged release is separate verified target. Do not prescribe newest version: choose supported compatible versions, lock exact dependency graph with hashes where feasible, document pin/upgrade policy, license obligations and reproducible commands. The app must run without an installed developer Python runtime if packaged as standalone. A build may fetch approved dependencies; the installed runtime must work disconnected. No mandatory local server or cloud service. Qt licensing and distribution checklist needs actual license review (not legal advice).

## Proposed repository layout
```
src/vanguard/
  app.py                         # startup/DI only
  domain/                        # typed values, financial formula registry and policies
  application/                   # use cases and transaction boundaries
  infrastructure/                # DB/repositories, migrations, importers, export, backup
  presentation/                  # shell, tabs, models, UI and chart components
  assets/                        # fonts, icons, locally packaged content
  academy/                       # versioned original educational content
tests/
  unit/ integration/ e2e/         # isolated temp workspace, fixture IDs
docs/decisions/  plans/  evidence/
pyproject.toml                  # approved lint, type, test, packaging config
```
Layout is illustrative; favor a simple structure and adapt only with ADR. Domain imports no Qt or DB framework. UI calls application use cases, never SQL or authoritative formulas. Repositories return domain DTOs. Calculation result is immutable; presentation formats it. Application services own transactions and invalidation events. Background jobs use explicit cancellation/progress and don't touch Qt widgets off the UI thread.

## Workspace design
- Keep managed user workspace outside install directory and repo with OS-appropriate application data path; support owner-selected data directory. Isolate demo and real workspaces. A workspace contains manifest (workspace_id, schema/app version, created time), database, content-addressed documents, report snapshots, backups and bounded logs. No secrets.
- Stable opaque identifiers; issuer separate from security; effective-dated identifiers and exchange scope; scope and currency date on each fact.
- Facts revisioned by entity, reporting period/scope, account, taxonomy mapping, scenario/actual state. Record original label, value string, declared scale, ISO/owner-defined currency and denomination regime, source locator, date, verification state and revision lineage.
- Immutable source bytes hash (SHA-256) stored by content; file names metadata not path. Hash detects change, not issuer authenticity. Deduplicate identical file bytes; keep separate source associations if needed.
- Market observations keyed by security, timestamp/date, type, currency/denomination and source; macro observations keyed by series/definition, period, observation and release date. No implicit date merging.
- Calculation run stores formula_id/version, dependency input IDs/version, serialized policy, scenario, result + flags, snapshot hash; report stores calculation IDs, source versions, manifest and generated artifact hash.
- Portfolio event IDs idempotent and chronology deterministic (date + stable sequence); transactions reference security ID not ticker alone. Inconsistent/unsupported event state qualifies affected outputs.
- Academy content/attempts separate from live data. Practice cannot mutate monitored workspace.

## SQLite integrity
Enable and verify foreign_keys on every connection before transactions. Use parameterized SQL, explicit transactions, unique constraints and migration versions. Decimal values stored as validated decimal strings or scaled integers; don't trust SQLite REAL for ledger amounts. No silent type coercion. Choose connection/concurrency model and journal mode by spike, not assumption. In migration, back up prior version, run atomically where feasible, verify expected schema, foreign_key_check plus integrity_check, retain original on failure. Reject newer unsupported schema safely.
- Backup with SQLite backup API (or equivalent validated snapshot), not copy of live database alone. Coordinate snapshot with referenced immutable attachments; copy manifest-selected hashes, verify integrity, store temporary then rename, keep last good copy. Do not claim database snapshot alone guarantees attachment consistency.
- Restore into isolated path; verify manifest, traversal and hashes, DB integrity, schema compatibility and logical record references; prompt owner before switching. Test interruption and missing/corrupt attachment.
- Cache derived data by exact input/engine/policy hash; invalidate on upstream changes. Reopen historic report from immutable snapshot. No silent recalculation of old decisions.

## Technical spike evidence
Run a minimal Qt app with tabs, resizable data grid, a chart with tooltip, local fonts, a keyboard focus path and Arabic text. Compare Gtk/other only if necessary. Test packaging to clean local environment with network disabled; record CPU/RAM, OS, Python/Qt versions, install size, cold startup, latency, license inventory and unresolved driver issues. Choose widget/QML/plot tools from measured evidence. Keep spike separate from production code or promote only reviewed pieces.
## Engineering decisions
Use ADR for storage, concurrency, formula precision, import limits, chart framework, packaging, locale, policy defaults. Record why alternative rejected. Setup commands must work from fresh checkout; `pytest` candidate with deterministic fixture IDs, static checking and lint chosen in ADR, no broad network tests.
