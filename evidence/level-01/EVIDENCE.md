# Level 01 evidence
Recorded 21 December 2026 (Damascus time, UTC+3). Synthetic data only. Measurements: **box, not target device**.

## Final checks
| Command | Exit | Result |
|---|---|---|
| `PYTHONPATH=src .venv/bin/python -m pytest -q` | 0 | 33 passed |
| `.venv/bin/ruff check src tests` | 0 | All checks passed |
| `.venv/bin/ruff format --check src tests` | 0 | 32 files already formatted |
| `PYTHONPATH=src .venv/bin/mypy src tests` | 0 | no issues in 32 files |
| `bash packaging/install.sh --prefix /tmp/vg-l01-prefix` | 0 | desktop-file-validate OK |
| offline `unshare -rn` source smoke | 0 | xcb |
| offline installed launcher | 0 | xcb |

## Measurements (box, not target device)
| run | external wall s | app timer s | peak RSS KiB | plugin |
|---|---|---|---|---|
| 1 | 0.614 | 0.393 | 96088 | xcb |
| 2 | 0.640 | 0.395 | 96112 | xcb |
| 3 | 0.634 | 0.393 | 95892 | xcb |
Install size: 692M. Peak RSS ~94 MiB (under 400 MB proposed later-level budget; proxy only).

## Screenshots
See `screenshots/` and `level-01_screenshots.zip`.

## Not run
- Wayland on Omarchy
- Real 4 GB memory limit
- Owner laptop check (no results received)
