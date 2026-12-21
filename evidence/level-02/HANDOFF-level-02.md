# Handoff — Level 02: Companies, Evidence Vault, and Data Desk

- **Status:** `REVIEW` (implemented and verified on box; awaiting owner acceptance — NOT marked accepted)
- **Date:** 2026-12-21 (UTC+3)
- **Owner approvals honoured:**
  - Level 01 accepted (21 Dec 2026 15:05 UTC+3: "Good enough, proceed with level 02")
  - Private Bank UI Direction A (commit `51855af`) accepted and extended cleanly to Level 02
  - `openpyxl==3.1.5` pinned in `requirements.in` / `requirements.lock` / `pyproject.toml` / `packaging/install.sh`
  - PDF preview deferred to safe system viewer open + metadata/SHA-256/locator
  - Tolerance policy (D06): absolute tolerance based on source rounding (G002 fixture uses `0.01`)
  - File limits: 50 MB evidence document cap, 20 MB import file cap
  - Synthetic fixtures only; offline runtime; no remote / no push

## What Was Built

1. **Schema Migration v2 (`0002_companies_evidence.sql`)** with pre-migration snapshot and rollback protection:
   - Tables: `issuer`, `issuer_alias`, `security`, `security_identifier`, `watchlist_item`, extended `source_document`, `document_link`, `account_definition`, `account_alias`, `period`, `statement_revision`, `fact` (with SQLite `CHECK` enforcing `Missing` has `NULL` value), `import_batch`, `validation_result`, `stale_marker`.
2. **Pure Domain Layer (`src/vanguard/domain/`):**
   - `text_normalize.py` (Arabic diacritics/alef/ta-marbuta/alef-maksura + English casefold)
   - `entities.py` (Issuer, IssuerAlias, Security, SecurityIdentifier, `intervals_overlap`)
   - `facts.py` (RevisionStatus, AccountDefinition, `DEFAULT_TAXONOMY` with EN/AR labels, StatementRevision, FactRecord, StagedFactRow)
   - `reconciliation.py` (Decimal-only `check_balance_sheet`, `check_cash_flow`, `reconcile_facts` — G001–G003, no balancing plugs, Missing != 0, mixed currency & invalid value blocking)
3. **Infrastructure Layer (`src/vanguard/infrastructure/`):**
   - `vault.py` (allowlisted PDF/XLSX/CSV/MD/TXT/PNG/JPEG, signature checks, VBA macro rejection, 50 MB cap, SHA-256 content-addressed immutable read-only storage `documents/<ab>/<sha>`, path-traversal protection, safe system viewer open)
   - `importers.py` (bounded 20 MB CSV & XLSX staged importers, macro rejection, cached formula flagging, duplicate/mixed-currency detection, explicit `"0"` vs `Missing`)
   - `export.py` (safe CSV export with source SHA-256/filename/locator and spreadsheet formula-injection guard)
   - `backup.py` (attachment-aware backup manifest + staging verification + restore into new workspace + corrupt/missing attachment rejection)
   - `repositories/companies_repo.py` & `repositories/data_desk_repo.py`
4. **Application Layer (`src/vanguard/application/`):**
   - `companies.py`, `evidence.py`, `data_desk.py`, updated `workspaces.py` (seeds demo workspace with synthetic `DEMO-CORP`, `DEMO-BANK`, ticker rename history, vault source, and committed synthetic corporate facts; keeps real workspace empty of issuers/facts).
5. **Private Bank UI (`src/vanguard/presentation/`):**
   - Live `Companies` and `Data Desk` tabs (removing `PLANNED` tags from live tabs/panels while keeping later-level tabs visibly `PLANNED`).
   - Live Left Panel: Arabic/English search, `All` / `Watchlist` filter pills, clickable Universe list.
   - Live Right Panel: scrollable **Source Inspector** (fact account, value/state, period/rev, source file, locator, SHA-256, `✓ Verified` vault integrity, `Open Source File`) + Workspace Health.
   - Updated Overview KPI tiles (Issuers, Source documents, Statement facts, Audit events).

## Verification Summary

- `pytest`: **44 passed** (exit 0)
- `ruff check`: **All checks passed** (exit 0)
- `ruff format --check`: **51 files already formatted** (exit 0)
- `mypy src`: **0 issues in 36 source files** (exit 0)
- `packaging/install.sh`: exit 0 (696 MiB on box; `desktop-file-validate: OK`)
- Offline `unshare -rn` CLI `diagnose` & GUI launch: exit 0 (214.1 ms startup, 100.4 MiB peak RSS on box)
- Screenshots: 5 real screenshots in `evidence/level-02/screenshots/`, all visually inspected and refined.

## Next Action

Owner review of Level 02 screenshots, evidence, and handoff. Do **not** mark Level 02 accepted or start Level 03 until owner approves.
