# Level 07 — Manual Market, Screener and Macro Intelligence

Status: approved for development by the owner in chat (21 December 2026).
Baseline: accepted Level 06, commit 291e5ea00295d2b3f28371744da8f37afe80f26b.
Scope: P07-01 through P07-04; no portfolio ledger or automated advice, no live data.

## Decisions and defaults
- Python/PySide6/SQLite modular monolith; app 0.7.0; schema 8; registry 1.4.0.
- Offline manual source/dated release, explicit security and price basis; exact Decimal
  and positive scale. No extrapolation/forward-fill. Duplicate dates require deliberate
  revision and rationale; old observation immutable.
- Default freshness 7 calendar days, configurable per screen; explicit FX direction,
  purpose, currency regime, and freshness. No assumed Syrian exchange-rate definition.
- Annual consolidated as-reported released/verified financials only; exclude ambiguous
  inputs. Match security, period, class, price definition, basis, market, currency and
  denomination. No composite score. Median and midrank percentile only for two or more
  comparable securities. Mark zero/unknown liquidity as a warning, not an executable quote.
- Explicit CPI same-index analytical normalization; no issuer restatement. Denomination
  event with sourced effective date and factor. Explicit scenario assumption mapping
  only; no automatic changes or recommendation.
- Synthetic data only. Reuse pinned requirements; separate authorization obtained for
  isolated installation. No push to main or merge without separate authorization.

## Execution sequence
1. Read exact accepted checkpoint, verify baseline tests before modifying.
2. Add additive migration, backup/rollback, repositories, engine and golden cases.
3. Build recording/revision/import, screen filters, charts, macro calculators and
   source inspection; connect explicit corporate scenario revisions.
4. Add Academy lessons, deterministic tests and demo fixtures.
5. Run focused and full pytest, ruff check/format, mypy, offline prefix installation
   and installed launcher smoke; capture light/dark and narrow screenshots.
6. Evidence and handoff, request independent review/owner acceptance. No Level 08.

## Migration and rollback
0008 creates independent research tables referencing existing security IDs.
Keep a SQLite backup including committed WAL data before migration. Failure restores
backup through SQLite. Never roll back an open live workspace by copying files.
Owner should make a separate verified backup before applying the upgrade.

## Exact validation
```bash
QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q tests/unit/test_level07_market.py tests/integration/test_level07_market.py tests/e2e/test_level07_ui.py
QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q
.venv/bin/ruff check src tests scripts
.venv/bin/ruff format --check src tests scripts
.venv/bin/mypy src
QT_QPA_PLATFORM=offscreen PYTHONPATH=src .venv/bin/python scripts/capture_level07_screenshots.py
bash packaging/install.sh --python python3.13 --prefix /tmp/vanguard-l07-review-prefix
QT_QPA_PLATFORM=offscreen /tmp/vanguard-l07-review-prefix/bin/vanguard-os --workspace demo --data-dir /tmp/vanguard-l07-installed-smoke --smoke
```

Open review concerns: target Omarchy/Wayland/4 GB check; bank stress has no persisted
macro assumption linkage in this slice. Manually entered corporate action observations
retain source/date/basis without automatic adjustment of holdings (Level 08).
