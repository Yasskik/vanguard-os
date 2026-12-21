# Level 01 handoff
- Status: **REVIEW** (owner may mark ACCEPTED). Not accepted by the agent.
- Approved plan and ADRs: Level 01 plan approved by owner 21 Dec 2026 14:19. ADR-001 and ADR-002 **Approved** by owner the same message. Level 00 accepted earlier (21 Dec 2026 14:15, "All good, move forward").
- Before/after commit or diff identifiers: `fa2d9c1` (kit + Level 00 + ADRs), `e962e8a` (Level 01 implementation). Local only; no remote; no push.
- App/schema/formula/data versions: app 0.1.0; schema migration v1; no financial formulas.
- Actual environment: build box Debian 13, Python 3.13.5, PySide6 6.12.1, Qt 6.12.1, SQLite 3.46.1, Qt plugin xcb/offscreen. Target Omarchy/Arch Wayland 4 GB — laptop check still Not run.

## What changed
- Marked ADR-001 and ADR-002 Approved (owner 21 Dec 2026 14:19).
- Implemented Level 01 in `src/vanguard/`: package entrypoint, domain Amount, infrastructure (paths, db, migrations v1, manifest, audit, settings, backup/restore), application (workspaces, health), presentation shell/Overview/theme, CLI diagnose.
- Tests under `tests/unit`, `tests/integration`, `tests/e2e`.
- Packaging: `packaging/install.sh` (venv + launcher + .desktop).
- Evidence: `evidence/level-01/`.
- Live `CURRENT_STATE.md` and `docs/ACCEPTANCE_MATRIX.csv` updated to record Level 00 acceptance and Level 01 results (Level 01 not marked accepted).
- Spike remains in `spikes/level-00/`; never imported by `src/`.
- Local checkpoint commits only. No push. No remote.

## Observed evidence
| Acceptance ID | Command / demo | Exit/result | Evidence file | PASS / FAIL / NOT RUN / N/A |
|---|---|---|---|---|
| P01-01 | Shell screenshots + e2e tests + offline launch | exit 0; SAMPLE MODE on demo; Planned tabs; theme persist; keyboard | evidence/level-01/screenshots/; logs/offline_launch.txt; pytest | PASS on box (xcb); Wayland NOT RUN |
| P01-02 | pytest integration db + diagnose | 33 passed overall; FK on; rollback; persist | logs/pytest_final.txt; diagnose.txt | PASS |
| P01-03 | migration failure test | leaves original usable | pytest test_migration_failure_leaves_original | PASS |
| P01-04 | backup/restore + corrupt rejected | hash match; corrupt/path/missing rejected | pytest test_backup* | PASS |
| Lint/type | ruff / format / mypy | exit 0 each | logs | PASS |
| Install | packaging/install.sh + offline installed | exit 0; desktop-file-validate OK | logs/install.txt; offline_installed.txt | PASS on box |
| Extra | 4 GB / Omarchy laptop | — | — | NOT RUN |

## Manual owner demonstration (synthetic)
1. `cd /workspace/vanguard-os && QT_QPA_PLATFORM=xcb VANGUARD_DATA_DIR=/tmp/vg-demo PYTHONPATH=src .venv/bin/python -m vanguard --workspace demo`
2. Confirm SAMPLE MODE badge. Open Financials (Planned). Switch to Real workspace — badge gone, empty onboarding text.
3. Switch to dark theme, restart the app — theme stays dark.
4. Ctrl+Tab cycles tabs; Ctrl+K focuses Search (Planned); Ctrl+[ collapses left panel.
5. `PYTHONPATH=src .venv/bin/python -m vanguard diagnose --workspace real --data-dir /tmp/vg-demo`
6. Optional: `bash packaging/install.sh --prefix /tmp/vg-prefix` then run the launcher.

## Integrity/security/reliability
- Foreign keys ON; transaction rollback verified; migration failure restores prior DB; backup hash verify; corrupt backup rejected; offline `unshare -rn` exit 0.
- Synthetic data only. No network at runtime.

## Remaining issues
- Omarchy/Wayland and real 4 GB limit still Not run (no laptop results received).
- Full PySide6 install still ~692 MB; trimming/Arch package still open (D09 detail).
- No push; private GitHub when finished.

## Next step
Owner review and acceptance of Level 01. Independent read-only review recommended. Do not start Level 02 until approved.
