# ADR-001: Desktop stack, UI toolkit, packaging for Arch/Omarchy, resource budgets
- Status: **Approved**
- Date and owner approval: drafted 21 December 2026 (Damascus time, UTC+3). **Approved by owner** on 21 December 2026 at 14:19 (owner message: "I approve the Level 01 plan and building it, the two decision records, and local checkpoint commits. No push until finished.").
- Requirement/level: P00-01, P00-02, P00-03 (Level 00)

## Context and constraints
- VANGUARD OS is an offline-first, local-first financial research workstation. No runtime network access; all assets bundled.
- Target (owner decision, 21 Dec 2026): **Omarchy / Arch Linux**, Hyprland on **Wayland**. Owner: "Make it run in omarchy, arch Linux, I have python installed everywhere."
- Target device D08 (owner, 21 Dec 2026): **4 GB RAM, Intel i3 7th gen, SSD**.
- Repository (owner, 21 Dec 2026): **local repo first; push to private GitHub (Yasskik) when finished**. The local repo `/workspace/vanguard-os` exists (`git init`, no commits yet).
- Financial integrity: Decimal arithmetic, Missing is not zero, provenance, no plugs (see ADR-002).
- Build box: Debian 13, Python 3.13.5, about 15 GiB RAM, X11/Xvfb. **Box results are labelled "box, not target device".**

## Options and evidence
### UI toolkit: PySide6 Qt Widgets vs Qt Quick/QML
| Criterion | Widgets | QML | Spike evidence (Widgets) |
|---|---|---|---|
| Chart interaction (hover tooltip, click point to source) | QtCharts widgets with direct Python signals | Needs QML/Python bridging | Tooltip shows value, unit and date; a Qt Test mouse click on the 2025 point opened the inspector ("Opened via: chart point click") |
| Data grids | QTableView + QAbstractTableModel, mature | TableView in Qt Quick, less direct control from Python | Grid shows "Missing" for missing dividends and "-10"/"0" style reported values unchanged |
| Keyboard / accessibility | Standard widget focus and keyboard navigation | Possible, more work | Not measured in spike (keyboard-only pass: Not run) |
| Arabic / fonts | QLabel with RTL layout direction and bundled font | Good text shaping too | Arabic label rendered with bundled IBM Plex Sans Arabic |
| Low resources | Widgets load only the modules used | QML runtime adds QML engine | Peak RSS about 102 MiB on the box (proxy only) |
| Packaging | Same PySide6 wheel | Same PySide6 wheel | venv + launcher + .desktop installed and launched offline |

No Widgets blocker was found, so the optional QML mini-spike was not built (plan section 16).

### Packaging for Arch/Omarchy
| Option | Result |
|---|---|
| A. Python venv + launcher + .desktop | **Tested** in a temporary prefix `/tmp/vg-spike-prefix`: `install_spike.sh --prefix DIR` created the venv, copied PySide6 offline from the spike venv, copied the app and bundled fonts, wrote the launcher and the .desktop file; `desktop-file-validate`: OK; launcher and .desktop Exec launched offline (exit 0). |
| B. Arch package (PKGBUILD) | Not built (not needed for Level 00). Possible later option for pacman install/uninstall. |
| C. PyInstaller standalone folder | Not built: the venv route worked, so the fallback was not needed. |

Install size observation: the full PyPI PySide6 wheel install is **692 MB** because the meta package pulls WebEngine, QML, translations, etc. A trimmed experimental copy with unused modules removed was **229 MB** and still launched (exit 0). Trimming is not yet a supported install step. Using Arch's `pyside6` package (system Qt) is another way to reduce size; not tested.

### Measurements (box, not target device)
| Item | Observed on box | Proposed target (plan 8B) |
|---|---|---|
| Cold start, external wall time incl. Xvfb start, first run after fresh install | 0.722 s | ≤ 5 s |
| Cold start, app timer to window shown | 0.53–0.59 s | ≤ 5 s |
| Peak RSS (process) | about 104,400–104,650 KiB (about 102 MiB) | ≤ 300 MB |
| Install size | 692 MB full; 229 MB trimmed experiment | record |
These are proxy numbers from a 15 GiB box. Behaviour under a real 4 GB limit: **Not run** (no 4 GB cgroup limit available to this user on the box). Omarchy/Wayland: **Not run** (no Omarchy machine here).

## Decision (Proposed)
1. **Stack:** Python 3 + PySide6 6.12.1 (Qt 6.12.1) + SQLite (standard library), modular desktop monolith as in ARCHITECTURE_CONTRACT.
2. **UI toolkit:** Qt Widgets, with QtCharts for charts.
3. **Packaging:** Option A, Python venv + launcher + desktop entry, installed under the user's home. PyInstaller only as fallback. Arch `pyside6` through `--system-site-packages` remains an option to test on the laptop (D09).
4. **Fonts:** bundle Inter, JetBrains Mono and IBM Plex Sans Arabic (all OFL), loaded at startup.
5. **Theme:** light by default, with a saved toggle for dark (proposed default, owner to confirm).
6. **Resource budgets:** adopt plan 8B as proposed targets to measure; adjust after the laptop check.
7. **Owner decisions recorded:** Omarchy/Arch target; D08 specs (4 GB RAM, i3 7th gen, SSD); local repo first, private GitHub when finished.

## Consequences
- Depends on the system Python on Omarchy (version unverified; Arch ships Python 3.14.x as of 21 Dec 2026). Wheels are abi3 for CPython 3.10+, so 3.13 and 3.14 are both covered by the same wheel.
- Needs `qt6-wayland` for native Wayland (listed in Omarchy v4.6.1 base packages). PySide6 wheel includes `libqwayland.so`.
- Disk use of the full wheel is large for a small SSD; trimming or Arch packages should be decided.
- Spike code stays in `spikes/level-00/` and is never imported by `src/`.

## Validation and rollback
- Evidence: `evidence/level-00/` (logs, screenshots, measurements).
- Laptop validation: `spikes/level-00/owner_check_omarchy.sh` (Not run on the laptop yet).
- Rollback: the spike is disposable; delete `spikes/level-00/` or the temporary install prefix. No user data is involved. No commits were made, so nothing needs reverting in git history.

## Follow-up and unresolved issues
- Owner approval of this ADR.
- D09 packaging choice; whether to trim unused Qt modules.
- Laptop results: Wayland plugin, memory, startup on 4 GB.
- Remaining open decisions: see `plans/level-00.md`.
