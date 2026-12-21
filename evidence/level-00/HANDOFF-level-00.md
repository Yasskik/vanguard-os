# Level 00 handoff
- Status: **REVIEW** (Proposed draft; owner may mark ACCEPTED). Not accepted.
- Approved plan and ADRs: Level 00 plan v2 (`/workspace/vanguard-os-plan/LEVEL_00_PLAN.md`) and Part B approved by Yamen on 21 Dec 2026 at 14:00. ADR-001 and ADR-002 are Proposed.
- Before/after commit or diff identifiers: no commits. Local repo `/workspace/vanguard-os` initialised with `git init`; all files untracked. No remote, no push.
- App/schema/formula/data versions: spike only; spike schema `PRAGMA user_version = 1`; no production app, no formula engine.
- Actual environment: box Debian 13, Python 3.13.5, PySide6 6.12.1, Qt 6.12.1, SQLite 3.46.1, X11/Xvfb (xcb). Target: Omarchy/Arch, Wayland, 4 GB RAM, i3 7th gen, SSD (not tested yet).

## What changed
- Created local repo `/workspace/vanguard-os` with a copy of the kit. Kit in `/workspace/vanguard-intake` unchanged; manifests verify (exit 0).
- `spikes/level-00/`: disposable PySide6 Widgets spike, isolated `.venv`, pinned `requirements.in`/`requirements.lock` (hashes), bundled fonts, install/measure/owner-check scripts, storage tests.
- Drafts (Proposed): `docs/decisions/ADR-001-stack-toolkit-packaging.md`, `docs/decisions/ADR-002-precision-storage.md`, `plans/level-00.md`, `evidence/level-00/`, `.gitignore`, `docs/proposed/CURRENT_STATE.proposed.md`, `docs/proposed/ACCEPTANCE_MATRIX.proposed.csv`, this handoff.
- `CURRENT_STATE.md`, `docs/ACCEPTANCE_MATRIX.csv`, `AGENTS.md` and the mandate were **not** edited.
- Deviations: spike lives in `spikes/level-00/` (plan allowed this). Owner check bundle includes offline wheels (254 MB) so the laptop needs no download.

## Observed evidence
| Acceptance ID | Command / demo | Exit/result | Evidence file | PASS / FAIL / NOT RUN / N/A |
|---|---|---|---|---|
| P00-01 | ADR drafts with alternatives, versions, storage, offline, tests, packaging, budgets | drafts written | docs/decisions/ADR-001-*.md, ADR-002-*.md | NOT RUN (owner review pending; Proposed) |
| P00-02 | Spike UI + screenshots | exit 0, 6 screenshots | evidence/level-00/screenshots/ | PASS on box (xcb); Wayland NOT RUN |
| P00-02 | Storage tests `.venv/bin/python -m pytest -v -p no:cacheprovider tests` | exit 0, 26 passed | evidence/level-00/logs/pytest.txt | PASS |
| P00-02 | Offline launch `unshare -rn ... --smoke` | exit 0 | evidence/level-00/logs/offline_launch.txt | PASS on box |
| P00-02 | Install `.desktop` + launcher | exit 0 | evidence/level-00/logs/install_spike.txt | PASS on box (temp prefix) |
| P00-03 | Environment, versions, commands | recorded | evidence/level-00/logs/versions.txt, EVIDENCE.md | recorded; owner review pending |
| Extra | Peak RSS / startup vs proposed budgets | ~102 MiB / ~0.53–0.72 s | evidence/level-00/logs/measurements.txt | proxy, box not target device |
| Extra | 4 GB limit | — | — | NOT RUN |
| Extra | Omarchy laptop check | — | — | NOT RUN (owner to run) |
| Lint/type | ruff check, ruff format --check, mypy | exit 0 each | evidence/level-00/logs/final_checks.txt | PASS |

## Manual owner demonstration (synthetic)
1. On the box or after copying the repo: `cd /workspace/vanguard-os/spikes/level-00 && QT_QPA_PLATFORM=xcb .venv/bin/python main.py`.
2. Open **Data Desk**. Tabs Financials, Banking, Valuation, Credit, Screener, Portfolio, Macro, Research, Academy, Settings & Data show "(Planned)".
3. Find the depreciation 2024 row: Value shows **Missing**. Select it: inspector shows State: Missing.
4. Hover the 2025 chart point: tooltip shows value, unit, date. Click it: inspector shows "Opened via: chart point click".
5. Click **Switch to dark theme** and back. Light is the default.
6. Look at the Arabic label at the top right.
7. Run `.venv/bin/python storage_demo.py` to see commit, rollback, Decimal round-trip, snapshot/restore and corrupt-copy rejection.
8. On the Omarchy laptop: `bash owner_check_omarchy.sh --show`.

## Integrity/security/reliability
- Foreign keys on; commit and forced rollback verified; Decimal TEXT round-trip exact; Missing not zero.
- Snapshot/restore with SHA-256 compare; corrupt, truncated, missing manifest and path traversal rejected; original untouched after failed restore.
- Offline launch under `unshare -rn` exit 0.
- Synthetic data only; no network at runtime.

## Remaining issues
- Major: target device not tested (Wayland, 4 GB, i3). Owner laptop check pending.
- Minor: full PySide6 install is 692 MB; trimming reached 229 MB experimentally.
- Minor: keyboard-only accessibility and tab-switch timing not measured.
- Process: no commits authorized; nothing pushed.

## Next step
Proposed only: owner reviews ADR-001, ADR-002 and evidence, runs the laptop check, and decides on acceptance of Level 00. Request independent read-only review. Do not start Level 01 until approved.
