# VANGUARD OS — Level 07 implementation evidence

**Status: ACCEPTED by owner on 21 December 2026; independent review and final general debug deferred.** Parent: accepted Level 06
`291e5ea00295d2b3f28371744da8f37afe80f26b`. Synthetic data only.
Platform: Debian 13 x86_64, Python 3.13.5, PySide6/Qt 6.12.1, SQLite 3.46.1,
openpyxl 3.1.5. App 0.7.0, schema 8, formula registry 1.4.0.
Exact baseline source files were verified via Git blob hashes. Prior binary
evidence/history was not needed for this partial-local snapshot.

## Evidence by requirement

| ID | Implemented behavior | Tests and evidence |
|---|---|---|
| P07-01 | Stable security, typed definitions, market/basis, source, scale, dated release, append-only revision, atomic import, stale and liquidity flags | `test_revision_as_of_and_duplicate`, `test_atomic_import_csv_and_xlsx`, `test_market_metrics_exact_and_ineligible`, screen screenshots; `market_repo.py`, `market.py` |
| P07-02 | Explicit FX definitions, direction, inverse, regime, date, purpose, denomination factor, no missing fallback | G029/G030 exact results; `test_fx_direction_and_regime`, `test_cpi_and_denomination`, `test_validation_and_sample_summary` |
| P07-03 | Same-series CPI analytical G031, release cutoff, revision history; original fact data unchanged | `test_cpi_and_denomination`, `test_revision_as_of_and_duplicate`, macro screenshots. Existing fact revision regression; dedicated issuer-restatement comparison not implemented. |
| P07-04 | Sortable filters, explicit mixed-model and basis exclusions, sample median/midrank, bar/scatter, CSV and screen filter persistence | `test_screen_exclusions_filters_and_csv`, `test_two_comparable_peers_and_basis_exclusion`, `test_market_macro_tabs_and_charts`; light/dark/narrow screenshots |
| Additional | v7 migration rollback with WAL; real vs demo; explicit corporate assumption revision | `test_upgrade_v7_wal_rollback`, `test_real_workspace_starts_empty`, `test_explicit_macro_assumption_revision` |

## Observed checks
- Level 06 clean baseline: `QT_QPA_PLATFORM=offscreen pytest -q`: **147 passed**, exit 0.
- Level 07 full regression: `QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q`: **159 passed**, exit 0 (logs `logs/regression-pytest.txt` and `logs/final-regression-pytest.txt`). The final source-inspector visual improvements were covered by the second full run; the last exact G029/G030/G031 unit and import parsing refinements were rechecked by the final isolated focused suite.
- Level 07 focused 12 tests in a network-isolated namespace:
  `unshare -rn env QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q tests/unit/test_level07_market.py tests/integration/test_level07_market.py tests/e2e/test_level07_ui.py`: **12 passed**, exit 0 (log `logs/offline-focused.txt`).
- Ruff check, ruff format check (121 files), mypy src (82 files): exit 0.
- `bash packaging/install.sh --python python3.13 --prefix /tmp/vanguard-l07-review-prefix`: exit 0; desktop-file-validate OK.
- Installed smoke `unshare -rn env QT_QPA_PLATFORM=offscreen .../bin/vanguard-os --workspace demo --data-dir /tmp/vanguard-l07-offline-smoke --smoke`: exit 0; app 0.7.0; synthetic workspace; peak approx 116 MB RSS. No network interface outside loopback. Logs retain exact observed report.
- Actual offscreen screenshots created by `scripts/capture_level07_screenshots.py`. Inspected light/dark, 1440x900 and 1024x768. Improved dark contrast, shortened lineage display, placed selected metric and status first, tuned chart sizes and tick labels. Horizontal scrolling intentionally exposes additional columns, inspector vertical scrolling for details.
- Initial regression after version/tab changes: 144 passed, 3 failed due to old assertions that expected 6 planned tabs and latest schema v7; updated only those assertions or constrained the dedicated v6→v7 migration test to v7. Then 159 passed. No test skipping.
- Separate approval obtained to install existing locked requirements into isolated environment (no new package).

## Known gaps / not run
See `HANDOFF-level-07.md` for current detailed limitations. Owner accepted the tested build and explicitly deferred general debug; not a final product release. Actual target hardware, interactive
owner visual verification, and true Wayland tests are Not run. No investment
advice, automatic corporate-action portfolio changes or compliance claim.
