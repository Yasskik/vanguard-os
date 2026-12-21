# Level 03 Evidence — Historical Financials, Contextual Academy MVP & First Research Dossier

- **Date:** 21 Dec 2026 (Asia/Damascus, UTC+3)
- **App version:** `0.3.0` | **Schema version:** `3` | **Formula Registry:** `1.0.0`
- **Build/test environment:** Debian 13 (box), Python 3.13.5, PySide6 6.12.1, Qt 6.12.1, SQLite 3.46.1, openpyxl 3.1.5
- **New dependencies added:** None (reused installed `PySide6.QtCharts`, `PySide6.QtGui.QPdfWriter`, `PySide6.QtPdf.QPdfDocument`, `openpyxl==3.1.5`)

## 1. Automated Verification Results
| Check | Command | Result |
|---|---|---|
| Full regression suite (L01 + L02 + L03) | `QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q` | **52 passed** (exit 0, 11.78s) |
| Lint | `.venv/bin/ruff check src tests` | **All checks passed** (exit 0) |
| Formatting | `.venv/bin/ruff format --check src tests` | **69 files already formatted** (exit 0) |
| Static typing | `.venv/bin/mypy src` | **Success: no issues found in 51 source files** (exit 0) |
| Packaging install | `bash packaging/install.sh --prefix /tmp/vanguard-l03-prefix` | **exit 0** (`installed 0.3.0 PySide6 6.12.1 openpyxl 3.1.5`, `desktop-file-validate: OK`) |
| Offline CLI diagnose | `unshare -rn ... /tmp/vanguard-l03-prefix/bin/vanguard-os diagnose` | **exit 0** (`Schema version: 3`, `Foreign keys: 1`, `Integrity: ok`) |
| Offline GUI launch smoke | `unshare -rn ... timeout 4 /tmp/vanguard-l03-prefix/bin/vanguard-os` | **exit 0** (clean startup, no network) |
| Kit manifest verification | `(cd /workspace/vanguard-intake && sha256sum -c MANIFEST.sha256)` | **OK** |

## 2. Sample Exported Research Dossier Artifacts (Synthetic DEMO-CORP)
- Immutable A4 PDF (3 pages, verified with `QPdfDocument`):
  - Path: `evidence/level-03/DEMO-CORP_sample_dossier.pdf`
  - SHA-256: `41bc9ea304c7c9aeae1e49222beeae43b6616d596445a51720f96c439e38f02e`
  - Verified contents: Private Bank header & `SAMPLE MODE · SNAPSHOT` badge, owner view `No view`, executive thesis, limitations & warnings, owner conclusion, 2-period historical statements, 14-metric ratio table with statuses, vector grouped bar chart, profit-to-cash bridge, evidence appendix with SHA-256 digest, Registry v1.0.0 & AI-assisted development disclosure, page numbers `Page 1 of 3`..`Page 3 of 3`.
- Editable companion files:
  - CSV: `evidence/level-03/DEMO-CORP_sample_dossier_metrics.csv`
  - XLSX: `evidence/level-03/DEMO-CORP_sample_dossier_workbook.xlsx` (`Statements`, `Ratios`, `Sources` sheets)

## 3. Visually Inspected UI Screenshots
All 7 screenshots were captured from the live PySide6 `ShellWindow` and dialogs and visually inspected (along with all 3 rendered PDF pages via `pdftoppm`):
1. `evidence/level-03/screenshots/01_financials_statements_light.png` — Financials tab (Light Private Bank theme), KPI ratio cards, Statements table, Formula Inspector & Source Inspector.
2. `evidence/level-03/screenshots/02_financials_ratios_dark.png` — Financials tab (Dark theme), 14-metric Ratios & Metrics table with Ready statuses and Formula/Source Inspector.
3. `evidence/level-03/screenshots/03_financials_charts_trend.png` — Performance Trend flat 2D grouped bar chart (Revenue, EBIT, Net Income, CFO).
4. `evidence/level-03/screenshots/04_financials_charts_bridge.png` — Profit-to-Cash waterfall bridge (mandate green `#177653` / adverse `#B94B50`).
5. `evidence/level-03/screenshots/05_academy_learn_card.png` — Contextual Academy Learn card (ROE, EN+AR, formula, live company operands, synthetic worked example, common errors, interactive exercise).
6. `evidence/level-03/screenshots/06_research_dossier_dialog.png` — First Research Dossier composer (default `No view`) & immutable snapshot version history with SHA-256 verification.
7. `evidence/level-03/screenshots/07_financials_narrow_1024.png` — Responsive narrow window check at `1024×720` (zero clipping or overlap).

## 4. Not Run (Requires Owner Hardware)
- Real Omarchy/Arch Linux Wayland launch & HiDPI visual check on owner laptop (Intel i3 7th gen, 4 GB RAM, SSD).
- 4 GB RAM memory pressure test on target hardware.
