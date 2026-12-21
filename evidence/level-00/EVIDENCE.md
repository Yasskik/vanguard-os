# Level 00 Part B evidence (Proposed; nothing marked accepted)
Recorded 21 December 2026, about 14:00–14:15 (Damascus time, UTC+3). All data synthetic. All measurements: **box, not target device** (box about 15 GiB RAM, Debian 13, X11/Xvfb; target is the 4 GB Omarchy laptop).

## Versions
See `logs/versions.txt`. Python 3.13.5, uv 0.13.8, PySide6 6.12.1, Qt 6.12.1, SQLite 3.46.1, pytest 9.2.0, ruff 0.17.8, mypy 2.5.0, pip-licenses 6.0.2, git 2.47.3. Licenses: `licenses.md`. Lock with hashes: `requirements.lock` (329 hash lines).

## Qt platform plugin
- Screenshots and default runs: **xcb** (X11 display :1 on the box).
- Offline runs under Xvfb: **xcb**. Offscreen run: **offscreen**.
- Wayland plugin `libqwayland.so` is present in the PySide6 wheel, but forcing `QT_QPA_PLATFORM=wayland` on the box aborted (exit 134) because there is no Wayland compositor.
- **Wayland on Omarchy: Not run.**

## Step results (plan section 16)
| Step | Command | Exit | Result | Evidence |
|---|---|---|---|---|
| B3–B8 UI | `QT_QPA_PLATFORM=xcb .venv/bin/python main.py --screenshots evidence/screenshots --report evidence/screenshots_report.json` (cwd spikes/level-00) | 0 | 6 screenshots; tooltip widget captured; click delivery "QTest mouse click delivered to chart point" | screenshots/, screenshots_report.json |
| B9–B10 tests | `.venv/bin/python -m pytest -v -p no:cacheprovider tests` | 0 | 26 passed | logs/pytest.txt |
| B9–B10 first run | same | 1 | 25 passed, 1 failed: `test_corrupt_snapshot_rejected`. Cause: the test overwrote bytes 200–240 with zeros, and those bytes were already zero, so the file was unchanged. Test fixed to write 0xFF bytes. | logs/pytest_run1_failed.txt |
| Storage demo | `.venv/bin/python storage_demo.py` | 0 | foreign_keys=1; FK violation rejected; commit 55→56 rows; Decimal TEXT round-trip equal; rollback left 0 partial rows; snapshot/restored hash match; corrupt copy rejected | logs/storage_demo.txt |
| B11 install | `./install_spike.sh --prefix /tmp/vg-spike-prefix` | 0 | venv + launcher + .desktop; desktop-file-validate OK | logs/install_spike.txt |
| B12 offline | `unshare -rn ... --smoke` for source, installed full, installed trimmed, .desktop Exec, offscreen | 0 each | launched with only loopback interface down-listed; curl inside namespace failed (exit 6), proving no network | logs/offline_launch.txt, logs/offline_source.txt |
| B13 measure | `./measure_spike.sh /tmp/vg-measure-fresh 5` | 0 | see below | logs/measurements.txt |
| Lint | `.venv/bin/ruff check .` | 0 | All checks passed | logs/final_checks.txt |
| Format | `.venv/bin/ruff format --check .` | 0 | 6 files already formatted | logs/final_checks.txt |
| Types | `.venv/bin/mypy main.py spike_storage.py spike_data.py storage_demo.py tests` | 0 | no issues in 5 files | logs/final_checks.txt |
| B14 4 GB limit | — | — | **Not run**: no 4 GB cgroup limit available | resource_limit_tools_check.txt |
| B15 laptop check | `bash owner_check_omarchy.sh` on Omarchy | — | **Not run** on laptop; simulated on box (exit 0, xcb) | owner_check_simulation/ |

First lint/type run (`logs/lint_typecheck_run1.txt`) failed: ruff found 10 issues, mypy found 6 errors. They were fixed (unused noqa kept only where E402 applies, ClassVar annotation, Optional checks for QApplication.instance(), Decimal check before float conversion for chart pixels, formatting).

## Measurements (box, not target device)
Full install, fresh prefix, 5 runs under Xvfb (xcb):

| run | external wall s (incl. Xvfb start) | app timer to window shown s | peak RSS KiB | plugin |
|---|---|---|---|---|
| 1 (first launch) | 0.722 | 0.587 | 104536 | xcb |
| 2 | 0.651 | 0.534 | 104468 | xcb |
| 3 | 0.636 | 0.526 | 104648 | xcb |
| 4 | 0.658 | 0.538 | 104560 | xcb |
| 5 | 0.662 | 0.536 | 104404 | xcb |

- Peak RSS about 102 MiB, under the proposed 300 MB spike target (proxy only).
- Startup well under the proposed 5 s (proxy only).
- Install size: 692 MB full (PySide6 wheel with WebEngine/QML/translations); 229 MB trimmed experimental copy (launched, exit 0).
- `/usr/bin/time` is not installed on the box; peak RSS comes from `resource.getrusage` ru_maxrss in the app.

## Screenshots
| File | Shows |
|---|---|
| screenshots/01_datadesk_light.png | Light theme (default), tabs with Planned labels, grid, chart, inspector |
| screenshots/02_grid_missing_selected_light.png | Missing depreciation row selected; grid shows "Missing", inspector shows Missing |
| screenshots/03_chart_tooltip_light.png | Tooltip "Closing cash: 100 XTS" and line "Closing cash: 100 XTS | period end 2025-12-31" |
| screenshots/04_chart_click_opens_inspector_light.png | Chart point click opened inspector: "Opened via: chart point click", value 100 |
| screenshots/05_arabic_label_light.png | Arabic sample label with bundled IBM Plex Sans Arabic |
| screenshots/06_datadesk_dark.png | Dark theme with wine-red tokens |
Zip: `level-00_screenshots.zip`.

## Integrity
- `sha256sum -c MANIFEST.sha256` in `/workspace/vanguard-intake`: exit 0. In `/workspace/vanguard-os`: exit 0.
- Spike fixture copies are byte-identical to kit fixtures (SHA-256 compared).
- Mandate PDF and Markdown not edited.

## Not run / limitations
- Real 4 GB memory limit: Not run.
- Omarchy laptop, Wayland plugin, Hyprland tiling/scaling: Not run.
- Keyboard-only accessibility pass: Not run.
- Tab switch timing: not measured.
- Install into the real home prefix (`~/.local/...`) on Omarchy: Not run (tested only in a temporary prefix on the box).
- Arch `pyside6` system package route: Not run.
