# VANGUARD OS
**An offline financial research workstation.** Evidence before conclusions; understanding before automation.

VANGUARD OS is an AI-assisted desktop application for independent company research, financial modeling, investment comparison and accounting education. It began with the Damascus Securities Exchange as its primary research universe and supports manually supplied information from other markets. It is not an operating system, broker, live market terminal, accounting ERP or automated investment adviser.

> **0.10.0rc1 — review candidate.** Source reconstructed from the owner's verified offline package. Levels 00–09 have recorded owner acceptance with qualifications; Level 10 release acceptance is open. The package is for private review, not a certified or publicly redistributable product. See [release status](docs/guides/RELEASE_STATUS.md).

![VANGUARD command center, synthetic demonstration at Level 09](evidence/level-09/screenshots/01_command_center_light.png)

*Historical application screenshot (Level 09, synthetic workspace). It is not a screenshot of the later release candidate.*

## What it does

| Workspace | Purpose |
| --- | --- |
| Overview | Research pipeline, data quality and portfolio summary |
| Companies | Issuers, profiles, securities and source-linked context |
| Data Desk | Local evidence, CSV/XLSX staging, mapping, reconciliation and revisions |
| Financials | Historical statements, ratios, charts and annual scenario forecasts |
| Banking | Bank-specific targets, profitability, asset quality, capital and stress analysis |
| Valuation | Corporate DCF, sensitivities and bank-oriented DDM / residual income |
| Credit | Loan schedules, cash flow available for debt service, DSCR and credit memos |
| Screener / Macro | Manually sourced price, FX and economic observations; like-for-like comparison |
| Portfolio | Cash-equity events, weighted average cost, marks, NAV and performance |
| Research | Analyst-authored thesis, evidence, immutable report snapshots |
| Academy | Formula definitions, learning paths, original synthetic exercises |
| Settings & Data | Local preferences, backups, fresh-root recovery, diagnostics and audit |
| Opportunities | Equal-capital, same-horizon forward scenarios across manually specified assets |

The **Formula Inspector** explains supported values through runtime operands, formula versions, source identifiers, calculation trees, exact results and warnings. Its coverage is broad, not universal. The **Investment Opportunity Desk** compares equity, gold, silver, Treasury bills/bonds, cash and deposits under explicit assumptions. Neither generates buy/sell instructions.

## Getting started

### Recommended for the owner: offline bundle

Use the privately delivered `VANGUARD-OS-0.10.0rc1-linux-x86_64.tar.gz` and independently supplied [SHA-256](packaging/offline-candidate/archive.sha256). See the [installation and recovery guide](docs/guides/INSTALLATION.md). The repository contains source and installer scripts, **not the compiled third-party wheelhouse or the bundled installer archive**.

In a freshly extracted, verified bundle directory on compatible x86-64 Linux:

```bash
bash preflight.sh
bash verify.sh
bash install.sh
~/.local/bin/vanguard-os
```

Choose **Demo** to explore synthetic data or **Actual** for a blank working environment. No root privileges or internet are needed by the bundled installer. Back up research before switching versions.

### Developer source checkout

Use CPython 3.13 (the historical build reference); compatible candidate installer range is 3.11–3.15 with glibc >= 2.34, but other Python versions and real Omarchy hardware remain unverified. A source build needs the pinned dependencies; downloading them is a separate build-time action.

```bash
git clone https://github.com/Yasskik/vanguard-os.git
cd vanguard-os
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements.lock
PYTHONPATH=src .venv/bin/python -m vanguard
```

Alternatively use the privately supplied offline wheels and runtime lock as described in the [developer guide](docs/guides/DEVELOPMENT.md). Source installation and the managed offline installer are separate flows.

## Documentation

| Guide | What it covers |
| --- | --- |
| [User handbook](docs/guides/USER_HANDBOOK.md) | End-to-end workflow and every tab, from first company to research report |
| [Installation and recovery](docs/guides/INSTALLATION.md) | Requirements, verification, installation, data locations, backups, repair, rollback |
| [Financial methodologies](docs/guides/METHODOLOGIES.md) | Core formulas, units, missing data, trace inspection, portfolio and cross-asset scenarios |
| [Development and architecture](docs/guides/DEVELOPMENT.md) | Module map, code boundaries, schema, tests, contribution and packaging |
| [Release status and provenance](docs/guides/RELEASE_STATUS.md) | Reconstructed snapshot, historical checkpoints, verification and outstanding gates |
| [Changelog](CHANGELOG.md) | Documented capabilities and historical milestones |
| [Project governance](AGENTS.md) | Owner approval, engineering standards, and boundaries |

The original [mandate](docs/MASTER_MANDATE.md), [architecture contract](docs/ARCHITECTURE_CONTRACT.md), [financial engine contract](docs/FINANCIAL_ENGINE_CONTRACT.md), [design system](docs/DESIGN_SYSTEM.md), [acceptance matrix](docs/ACCEPTANCE_MATRIX.csv), [release gate](docs/RELEASE_GATE.md), [ADR records](docs/decisions/) and [roadmap](PLANS.md) are preserved.

## Research and privacy principles

- Manual, source-linked research; local SQLite persistence; no account, cloud synchronization, quote feed, telemetry or broker connection in the designed runtime.
- Decimal-based financial calculations; missing inputs are not silently zeroed.
- Explicit dates, currency, denomination, source and scenario; a valuation is an estimate, not a fact.
- No automatic investment recommendation. Real research must be independently checked before use.
- Demo fixtures are fictional and separate from the user's actual research.
- The repository does not contain the owner's actual company files, research database, portfolio, backups or credentials.

The application has **no explicit public source license**. Repository availability is not a grant of reuse or redistribution rights. Bundled fonts have SIL Open Font License notices; third-party Python/Qt terms must be reviewed separately. See [candidate security and licensing notes](packaging/offline-candidate/SECURITY_AND_LICENSES.md). No production readiness, financial certification or compliance is claimed.
