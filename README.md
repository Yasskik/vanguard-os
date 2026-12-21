# VANGUARD OS

A private, offline financial research workstation for desktop Linux, built for company research on the Damascus Securities Exchange and for academic learning.

VANGUARD OS runs entirely on your own computer. It makes no network requests, sends no telemetry and never updates itself. All data stays in local files.

## Current status

Levels 00 to 05 are accepted. Level 06 (Credit Analysis) is built and waiting for review. Levels 07 to 10 are still ahead.

| Level | Area | Status |
|---|---|---|
| 00 | Discovery and architecture | Accepted |
| 01 | Application shell, SQLite storage, backup and restore, packaging | Accepted |
| 02 | Company universe, data vault, staged CSV/XLSX import, reconciliation | Accepted |
| 03 | Historical financials, charts, Academy, A4 company dossier PDF | Accepted |
| 04 | Forecasting and corporate valuation (DCF, sensitivity heatmap) | Accepted |
| 05 | Banking metrics, stress scenarios, DDM and residual income | Accepted |
| 06 | Credit analysis (loan schedule, CFADS, DSCR, credit memo) | In review |
| 07–10 | Screener, portfolio, research, offline release | Planned |

## Features so far

- Company list with Arabic and English search, and a data desk that imports CSV and XLSX files in stages and reconciles them.
- Historical financial statements, ratios and charts, with a formula inspector that shows how each number is calculated.
- Annual three-statement forecasts under Base, Adverse, Favorable and Custom scenarios.
- Corporate valuation with FCFF/DCF, terminal value, an enterprise-to-equity bridge and a sensitivity heatmap.
- Banking workspace with bank ratios (NIM, NPL, coverage, loan-to-deposit, CAR and more), educational stress scenarios, and dividend discount and residual income valuation. Corporate DCF is blocked for banks by default.
- A4 PDF reports, CSV and XLSX exports, and Academy learning cards.
- Light "Private Bank" theme (ivory, burgundy and brass) and a dark theme.

## Principles

- Money is stored and calculated with exact decimals, never binary floating point.
- A missing value is shown as N/A. It is never treated as zero or filled in silently.
- Currencies are never converted without being asked, and results record where their inputs came from.
- Valuations are assumptions, not facts, and the app never gives Buy, Hold or Sell advice.
- The demo workspace uses clearly labelled synthetic data.

## Requirements

- Arch Linux or Omarchy (also tested on Debian 13)
- Python 3.13 or newer
- PySide6 (Qt 6) and openpyxl, installed into a local virtual environment

## Install and run

```bash
git clone https://github.com/Yasskik/vanguard-os.git
cd vanguard-os
python3 -m venv .venv
.venv/bin/pip install -r requirements.lock
PYTHONPATH=src .venv/bin/python -m vanguard
```

On a machine with internet, `pip install -r requirements.lock` downloads the pinned packages. `packaging/install.sh --prefix ~/.local` then copies the app from that virtual environment into your user folder and adds a launcher and a desktop entry, without using the network. The original development kit notes are kept in [KIT_README.md](KIT_README.md).

## Development checks

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/pytest
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy src
```

## Repository layout

- `src/vanguard/` application code (domain, application, infrastructure, presentation)
- `tests/` unit, integration and interface tests
- `plans/` approved plan for each level
- `evidence/` screenshots, sample reports and test logs for each level
- `docs/` mandate, architecture and financial contracts, and decision records
- `fixtures/` synthetic sample data

## License and fonts

Bundled fonts (Libre Baskerville, Inter, JetBrains Mono, IBM Plex Sans Arabic) are licensed under the SIL Open Font License.

## Working on this project with AI coding agents

This repository is set up so different coding agents can continue from the same files.

1. Read **AGENTS.md** first (canonical rules). Short pointers for other tools: `CLAUDE.md`, `GEMINI.md`, `.github/copilot-instructions.md`, `.cursorrules` — they only point here.
2. Then read **CURRENT_STATE.md** (what is done, current level, exact test commands), **PLANS.md** (roadmap), and the current level file under **prompts/**.
3. Approved plans live in **plans/**. Evidence for each finished level is under **evidence/level-XX/**.
4. Code layout is a modular monolith under `src/vanguard/`: `domain/` (pure Decimal engines), `application/`, `infrastructure/`, `presentation/`.
5. Typical checks from the repo root:

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q
.venv/bin/ruff check src tests scripts
.venv/bin/ruff format --check src tests scripts
.venv/bin/mypy src
```

Do not mark a level ACCEPTED yourself, push without the owner asking, or add network calls. Runtime stays offline.
