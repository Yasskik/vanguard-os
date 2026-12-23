# Developer and architecture handbook

[Documentation home](../../README.md) · [Release status](RELEASE_STATUS.md)

## 1. Operating model

Read [AGENTS.md](../../AGENTS.md), [CURRENT_STATE.md](../../CURRENT_STATE.md), [PLANS.md](../../PLANS.md) and the governing mandate before changes. This is a modular monolith with the PySide6/Qt Widgets presentation layer, Python financial engines, SQLite, local filesystem and openpyxl import/export. Runtime is intentionally disconnected. Do not introduce web APIs, remote AI, telemetry, automatic data uploads or broker access.

```mermaid
flowchart TD
    UI[Qt presentation] --> UC[Application services]
    UC --> D[Domain: Decimal engines and policy]
    UC --> R[Infrastructure repositories]
    R --> S[(SQLite)]
    UC --> F[Local file vault and reports]
    D --> T[Calculation traces]
    T --> UC
    UC --> UI
```

Application services coordinate use cases and persistence; domain engines should not import Qt or database access. The infrastructure layer handles SQLite, source files, import/export, report generation and settings. Do not add authoritative financial formulas to UI widgets. Existing architecture exceptions should be treated as technical debt, not precedents.

## 2. Source checkout and dependencies

The recovered candidate's source package is under `src/vanguard/`; it matches the verified candidate archive's app source bytes. Dependencies are locked in `requirements.lock`; the original candidate runtime-only lock, bootstrap lock and dependency inventory are under [packaging/offline-candidate](../../packaging/offline-candidate/). The original binary wheels are deliberately not committed.

With approved network access at build time:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements.lock
PYTHONPATH=src QT_QPA_PLATFORM=offscreen .venv/bin/python -m vanguard --workspace demo --data-dir /tmp/vanguard-demo-dev --smoke
```

If you have the verified private bundle instead, use its installer for runtime verification or bootstrap a disposable developer venv from those local runtime wheels only. Development dependencies such as pytest, Ruff and mypy are not part of the private runtime wheelhouse. Acquire their pinned builds separately only with authorization.

Avoid mixing Python versions when copying venv packages. Do not reuse the actual owner's data root for tests. Use an isolated home/config/data directory and synthetic fixtures.

## 3. Repository map

| Path | Responsibility |
| --- | --- |
| `src/vanguard/app.py`, `__main__.py`, `cli.py` | Startup, options, app diagnostics |
| `src/vanguard/domain/` | Entity/fact types, amount parsing, reconciliation, research data |
| `src/vanguard/domain/engine/` | Registry, historical metrics, forecasting, DCF, banking, credit, portfolio, macro/screener, formula traces, opportunities |
| `src/vanguard/application/` | Workspace setup, company/data desk, analysis use cases, demos, research, opportunity freezing and maintenance |
| `src/vanguard/infrastructure/` | SQLite connection, schema migration, repositories, attachments, safe imports, exports, backup/restore and settings |
| `src/vanguard/presentation/` | Shell and context, screens, charts, styles, Formula Inspector, Opportunity Desk |
| `src/vanguard/assets/fonts/` | Local fonts and notices |
| `fixtures/` | Synthetic sample data and golden cases |
| `tests/unit/`, `tests/integration/`, `tests/e2e/` | Historical Level 00–09 test sets; latest unpublished tests were not in the archive |
| `packaging/` | Legacy developer installer and recovered candidate installer source |
| `docs/`, `plans/`, `prompts/` | Mandate, contracts, governance, level plans and prompts |
| `evidence/` | Historical test evidence, synthetic reports/screenshots and recovery validation |

## 4. Persistence and migration

The candidate uses schema 12, formula registry 1.6.0 and app version 0.10.0rc1. Earlier migrations build the company/evidence infrastructure, forecasts, banking, credit, macro observations, portfolio and research. Migrations 0011 and 0012 respectively add immutable formula traces/links and opportunity comparisons, revisions, snapshots and PDF/CSV/JSON artifacts. Their SQL has update/delete triggers enforcing snapshot immutability within the application database.

Migrations are ordered and checksum-tracked. Use SQLite foreign keys and integrity checks, transaction boundaries, schema-aware backup/restore and explicit versioned migrations. Do not silently downgrade an installed actual database. Test on a copied synthetic root and preserve both prior fixture expectations and data lineage.

The trace repository archives canonical payload by digest, linking it to modeled snapshots. Opportunity revisions contain separate input/evidence/result JSON and SHA-256 fields. The result uses calculated facts/assumptions frozen at the time of the snapshot, not mutable recalculation on reopen. Report artifacts are stored with hashes.

The app keeps distinct demo/real workspace roots and managed documents. Do not place the research database or backups beneath a Git checkout. Never put private attachments, exports or logs into fixtures.

## 5. Verification commands

Historical test command set:

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q
.venv/bin/ruff check src tests scripts
.venv/bin/ruff format --check src tests scripts
.venv/bin/mypy src
```

The previous Level 09 branch contains 181-passed historical evidence and post-change focused logs. **These results are not a fresh full-suite result for the recovered candidate.** The offline bundle contains app files but does not contain post-Level-09 development tests/evidence or developer tool wheels. Review [recovery evidence](../../evidence/recovery-0.10.0rc1/README.md) for what was actually rerun.

For a focused source smoke use `PYTHONPATH=src` and an isolated data root. For verification of the full private installer, run preflight and verify in the original extracted bundle and install into a dedicated scratch home using `--home` and `--desktop-home`. Keep actual data untouched. Do not claim real Wayland, isolated network instrumentation or full performance checks from a headless smoke alone.

Verification tiers:
1. Pure engine tests: exact Decimal, golden cases, invalid/missing/negative/mismatched values and trace semantics.
2. Integration: migrations, revisions, SQLite integrity, idempotency, backup/restore, immutable snapshots, hostile imports and report artifacts.
3. Qt end-to-end: real/synthetic isolation, expected tab interactions, keyboard, charts and reports in both themes.
4. Distribution: hash/manifest verification, disconnected installation, smoke, repair/rollback and uninstall, actual target device.
5. Owner and independent review: validate methodology, security/licensing and complete practical workflow.

For each result record exact command, platform, observed output and limitation. Never weaken a failing test or edit a golden value to force agreement.

## 6. Packaging conventions

The preserved [offline-candidate scripts](../../packaging/offline-candidate/) are distribution source evidence. Their shell wrappers expect the complete extracted bundle layout next to `offline_install.py`: `app/`, `wheelhouse/`, `licenses/`, `manifest.json`, runtime/bootstrap locks, documentation and inventory. The original bundle manifest is archived under `original-bundle-manifest.json`; this repository subtree intentionally is not a directly installable bundle. Do not rename the manifest and run installer on an incomplete checkout.

To reproduce an artifact, obtain verified, authorized dependency wheels and extracted notices, assemble the candidate layout with the exact app/fixtures, produce hashes for every expected file except the manifest itself, and validate the full file set and SHA-256. A changed artifact needs a new independent checksum and a fresh release check; do not present it as the original archive. No public binary publishing until distribution rights and Qt obligations are resolved.

## 7. Contribution and security

- Open a bounded plan, agree on scope and acceptance IDs, implement end-to-end, add focused tests, run regression/static checks and document results.
- Preserve owner-approved methodology and avoid changing scope without authorization. Use `docs/decisions/` for material decisions; don't self-approve acceptance.
- Use small, readable changes, explicit types and errors. Keep deterministic synthetic data; no real user material or credentials in Git, logs or PRs.
- Treat imports as untrusted, enforce bounds, validate path containment, reject unsafe formats/formulas and restore to a fresh root.
- Never claim production, formal accounting/regulatory compliance, investment suitability or full security without independent evidence.
- Report sensitive issues privately to the repository owner. A public issue should contain only a redacted description, versions, a synthetic reproduction script and appropriate impact.
- Before a runtime update, back up data and verify the schema, dependency pins, licenses, artifacts and installation on target. Keep the prior accepted release history intact.

AI assisted implementation, tests and these documents. Owner review and independent verification remain essential.
