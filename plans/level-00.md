# Level 00 implementation plan (record of approved plan v2 and Part B execution)
- Status: **Proposed** draft record. Nothing here is marked accepted.
- Scope/acceptance IDs: P00-01, P00-02, P00-03
- Predecessor acceptance/commit: none (first level). Local repo created with `git init`; no commits.
- Actual repo status/environment: `/workspace/vanguard-os` (kit copied from `/workspace/vanguard-intake`; both manifests verify). Build box Debian 13, Python 3.13.5, PySide6 6.12.1, Qt 6.12.1, SQLite 3.46.1. Target: Omarchy/Arch Linux, Wayland, 4 GB RAM, i3 7th gen, SSD.
- Owner decisions required: see "Open decisions" below.
- Non-goals: production implementation, financial engine, implementing every tab, commits, push, Level 01.

The approved plan text is `/workspace/vanguard-os-plan/LEVEL_00_PLAN.md` (version 2). This file records how Part B (plan section 16) was executed.

## Sequence (Part B steps)
| Task | Paths/component | Acceptance ID | Independent expected output | Test command | Result |
|---|---|---|---|---|---|
| B0 Approvals | — | — | approval recorded | — | Approved by owner 21 Dec 2026 14:00 |
| B1 Repo + venv | `/workspace/vanguard-os`, `spikes/level-00/.venv` | P00-03 | local repo, isolated env | `git init`; `uv venv` | Done, no commits |
| B2 Dependencies | `requirements.in`, `requirements.lock` | P00-01 | pinned versions with hashes | `uv pip install`, `uv pip compile --generate-hashes` | Done |
| B3–B8 UI spike | `spikes/level-00/main.py` | P00-02 | screenshots | `main.py --screenshots evidence/screenshots` | Done, 6 screenshots |
| B9–B10 Storage | `spike_storage.py`, `tests/` | P00-02 | tests pass | `.venv/bin/python -m pytest -v -p no:cacheprovider tests` | 26 passed, exit 0 |
| B11 Packaging | `install_spike.sh` | P00-02 | venv + launcher + .desktop installed | `./install_spike.sh --prefix /tmp/vg-spike-prefix` | exit 0; PyInstaller not needed |
| B12 Offline | launcher, source | P00-02 | exit 0 without network | `unshare -rn ... --smoke` | exit 0 |
| B13 Measurements | `measure_spike.sh` | P00-03 | numbers, box labelled | `./measure_spike.sh PREFIX 5` | recorded, box not target device |
| B14 4 GB limit | — | — | — | — | **Not run**: no 4 GB cgroup limit available on the box |
| B15 Laptop check | `owner_check_omarchy.sh` | — | owner runs it | `bash owner_check_omarchy.sh` | **Not run** on the laptop; simulated on the box |

## Proposed actual file layout
```
vanguard-os/
  AGENTS.md README.md CURRENT_STATE.md PLANS.md PROMPTS.md MANIFEST.sha256 .gitignore (Proposed)
  docs/  docs/decisions/ADR-001-stack-toolkit-packaging.md (Proposed)
         docs/decisions/ADR-002-precision-storage.md (Proposed)
         docs/proposed/CURRENT_STATE.proposed.md, ACCEPTANCE_MATRIX.proposed.csv
  plans/level-00.md (Proposed)
  evidence/level-00/ (logs, screenshots, reports)
  fixtures/ prompts/ templates/   (kit, unchanged)
  spikes/level-00/  (disposable; never imported by src/)
  src/vanguard/  tests/  tools/  packaging/   (not created; Level 01 onwards)
```

## Data, migration and rollback
- Synthetic fixtures only (`synthetic_corporate_facts.csv`, SHA-256 identical to the kit copy).
- Spike database lives in a temporary folder. Snapshot via SQLite backup API with SHA-256 manifest; restore verified into staging.
- Production migrations (Level 01+) will be versioned, transactional, and preceded by a verified snapshot.
- Rollback for Level 00: delete spike folder and temp prefixes; no commits to revert.

## Verification
See `evidence/level-00/EVIDENCE.md` for exact commands, exit codes and counts.

## Open decisions
- Approve ADR-001 and ADR-002 (Proposed).
- D09 packaging: confirm venv + launcher; choose wheel bundle vs Arch `pyside6`; decide on trimming unused Qt modules (692 MB vs 229 MB).
- Default theme: light (proposed).
- Resource budgets: adopt plan 8B targets after laptop measurement.
- D06 tolerance policy; D05 currency display; D07 locale; D10 retention.
- Commits: not authorized yet. Push to private GitHub only when finished.
- Owner laptop check (B15) still to be run by Yamen.

## Approval
Owner approved plan v2 and Part B on 21 Dec 2026 at 14:00. Level 00 acceptance is pending owner review. Level 01 not started.
