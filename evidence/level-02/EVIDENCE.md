# Level 02 Evidence — Companies, Evidence Vault, Data Desk

- **Date:** 2026-12-21 (UTC+3)
- **App version:** `0.2.0` | **Schema version:** `2`
- **Build/test box:** Debian 13 (x86_64), Python 3.13.5, PySide6 6.12.1, Qt 6.12.1, SQLite 3.46.1, openpyxl 3.1.5
- **Target hardware (Not run on device):** Omarchy / Arch Linux Wayland, Intel i3 7th gen, 4 GB RAM, SSD

## Automated Verification Results

| Check | Command | Exit Code | Result |
|---|---|---:|---|
| Format check | `.venv/bin/ruff format --check src tests` | 0 | 51 files already formatted |
| Lint check | `.venv/bin/ruff check src tests` | 0 | All checks passed |
| Static typing | `.venv/bin/mypy src` | 0 | Success: no issues found in 36 source files |
| Full test suite | `QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q` | 0 | **44 passed** (all Level 01 + Level 02 unit, integration, e2e) |
| Packaging install | `bash packaging/install.sh --prefix <tmp>` | 0 | Installed 0.2.0 (PySide6 6.12.1, openpyxl 3.1.5); `desktop-file-validate: OK`; size 696 MiB (box) |
| Offline CLI diagnose | `unshare -rn ... vanguard-os diagnose --workspace demo` | 0 | Schema v2, Foreign keys 1, Integrity ok |
| Offline GUI smoke | `unshare -rn ... python` (offscreen ShellWindow) | 0 | Startup 214.1 ms, Peak RSS 100.4 MiB (box, not target device) |
| Kit integrity | `cd /workspace/vanguard-intake && sha256sum -c MANIFEST.sha256` | 0 | All kit files OK |

## Requirements Coverage (P02-01 .. P02-05)

- **P02-01 (Companies, Securities, Ticker History, Arabic Search):**
  - `tests/unit/test_level02_domain.py::test_arabic_and_english_normalization`, `test_ticker_interval_overlap`
  - `tests/integration/test_companies_and_vault.py::test_ticker_rename_overlap_archive_and_arabic_search`
  - `tests/e2e/test_level02_ui.py::test_level02_companies_arabic_search_and_source_inspector`
- **P02-02 (Immutable Evidence Vault & Safe Paths):**
  - `tests/integration/test_companies_and_vault.py::test_evidence_vault_allowlist_dedup_limits_and_safety`
- **P02-03 (Staged CSV/XLSX Import, Missing vs Zero, Macro/Formula Safety):**
  - `tests/integration/test_data_desk_and_backup.py::test_staged_csv_import_cancel_commit_correction_inspector_and_export`
  - `tests/integration/test_data_desk_and_backup.py::test_xlsx_import_formula_flag_zero_vs_missing_and_macro_rejected`
- **P02-04 (Reconciliation G001–G003, Revisions, Downstream Stale Marker, Source Inspector):**
  - `tests/unit/test_level02_domain.py::test_reconciliation_g001_g002_g003`, `test_missing_never_treated_as_zero_and_mixed_currency_blocked`
  - `tests/integration/test_data_desk_and_backup.py::test_staged_csv_import_cancel_commit_correction_inspector_and_export`
- **P02-05 (Attachment-Aware Backup & Restore, Migration v1 -> v2):**
  - `tests/integration/test_data_desk_and_backup.py::test_attachment_backup_restore_and_corruption_rejection`
  - `tests/integration/test_data_desk_and_backup.py::test_migration_v1_to_v2_creates_pre_migration_snapshot`

## Real Screenshots (Visually Inspected)

1. `evidence/level-02/screenshots/01-companies-arabic-search-light.png` — Companies tab (light), live Arabic alias search (`الأرز`), `DEMO-CORP` profile + ticker history (`DEMO:CMFG` -> `DEMO:CEDR`), Private Bank UI.
2. `evidence/level-02/screenshots/02-data-desk-staged-import-light.png` — Data Desk tab (light) with staged CSV import preview card, validation summary, and Commit/Cancel controls.
3. `evidence/level-02/screenshots/03-data-desk-inspector-light.png` — Data Desk tab (light) showing committed `READY` facts, `FS.BS`/`FS.CASH` reconciliation (diff 0), Evidence Vault, and right-panel Source Inspector (`✓ Verified`).
4. `evidence/level-02/screenshots/04-data-desk-inspector-dark.png` — Data Desk + Source Inspector in Dark theme.
5. `evidence/level-02/screenshots/05-companies-narrow.png` — Companies tab at narrow 920×660 window size.

## Not Run / Deferred

- Real Omarchy / Arch Linux Wayland laptop test (Intel i3 7th gen, 4 GB RAM, SSD) — Not run.
- In-app PDF rendering — deferred per owner-approved default; safe system viewer open + SHA-256/metadata/locator implemented.
- GitHub push — deferred per owner policy (no remote configured, local commits only).
