# Level 08 — Cash-equity portfolio ledger, marks, return and risk

Owner approved the plan and weighted-average defaults on 21 December 2026.
Level 07 accepted with remaining gaps explicitly deferred to final general debug.
Level 07 GitHub review branch published after connector authorization; local accepted checkpoint retained.
Requirements P08-01–05; mandate §§18–19, 24. No unrelated future-level features.

## Approved scope and methodology
- Single account per portfolio, separate demo/real workspace DBs; immutable WAC per
  portfolio. Only cash equities/ETFs selected from stable securities. No margin,
  leverage, derivatives, shorts or broker execution. Separate portfolios/account
  identifiers. Transfers across portfolio boundary are external flows.
- Append-only event rows, stable IDs, unique chronological date/sequence, explicit
  reversal (retain original; deterministic replay), decimal text and exact unit
  currency/regime. Duplicate identical IDs idempotent, conflicting IDs rejected.
  Fees on buys enter cost, on sells reduce proceeds. Dividends/income and fees/tax
  internal; actual FX event explicit both unit cash amounts. Sourced split ratio
  changes quantity, not aggregate basis. Unsupported/review rows do not post and
  qualify aggregate. No negative cash/quantity even after corrections.
- Base currency/regime owner-selected; explicit exact-date portfolio FX purpose,
  no fallback, matching unadjusted price marks; 7-day freshness configurable.
  Historical marks may be shown as evidence, never assumed current NAV. Missing,
  ambiguous, stale or incompatible marks suppress full NAV; show covered amount.
- P&L = complete NAV less translated net external contributions since inception.
  Local-currency realized/unrealized, income and expenses separately. FX cashflow
  translations only with dated verified observations. Exact TWR links periods using
  verified pre/post external-flow values. No Modified Dietz or invented risk.
- Manual statement reconciliation dated and sourced; immutable report snapshot JSON
  hash, CSV and PDF; backup/restore through existing mechanism.
- Portfolio tab with holdings, transactions/preview, coverage, reconciliation,
  performance and charts using exact authoritative points; contextual Formula info
  traces (symbolic + actual values, source IDs, statuses). Full universal inspector
  and equal-capital gold/silver/bond/equity opportunity comparison remain Levels
  11/12 per owner addendum; preserve trace and valuation inputs here.

## Sequence
1. Add schema v9 and pure domain; storage and deterministic tests.
2. Connect market/FX/reconciliation/performance and report snapshots, demo fixtures.
3. Build UI and Academy entries; verify accessibility and offline charts/exports.
4. Focused + full pytest, lint/type checks, installer/smoke inside network namespace,
   screenshots and restore validation. Record actual evidence and review gaps.

## Commands
```bash
QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q tests/unit/test_level08_portfolio.py tests/integration/test_level08_portfolio.py tests/e2e/test_level08_ui.py
QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q
.venv/bin/ruff check src tests scripts
.venv/bin/ruff format --check src tests scripts
.venv/bin/mypy src
QT_QPA_PLATFORM=offscreen PYTHONPATH=src .venv/bin/python scripts/capture_level08_screenshots.py
bash packaging/install.sh --python python3.13 --prefix /tmp/vanguard-l08-review-prefix
unshare -rn env QT_QPA_PLATFORM=offscreen /tmp/vanguard-l08-review-prefix/bin/vanguard-os --workspace demo --data-dir /tmp/vanguard-l08-review-data --smoke
```

Additive migration; existing SQLite snapshot rollback. No dependency additions. Owner
must back up any actual workspace before upgrading. No main push without explicit
authorization. Target hardware and final general debug deferred, with all limitations recorded.
