# Level 09 approved plan (21 December 2026)
Prerequisite: Level 08 owner accepted, existing 171 regression + 23 final focused checks; separate review-branch publication.
P09-01–04. No new packages, no runtime network, no user financial data, no main push. English UI; owner deferred Arabic glossary, full RTL and new XLSX export. Owner-only Buy/Hold/Sell/No view. No automatic financial recommendation. No Level 10+ or Opportunity Desk. Legacy Arabic lesson titles and existing XLSX exports remain unchanged.

1. Add schema 10 for append-only research thesis versions and isolated course progress/attempt details. Migration 9→10 additive with existing SQLite pre-migrate snapshot and transactional rollback. Store source/record IDs, model versions and exact values in canonical JSON with digest; capture associated warnings/staleness. Explicit date and workspace identity; retain prior revisions. Use current financial and repository services, no independent re-calculation.
2. Research: five templates (corporate/equity, bank, credit, portfolio, macro), selected source-linked immutable records; evidence for/against, analyst verdict, date/review trigger/limitations, draft vs Ready/Qualified/blocked distinction. Export A4 PDF, safe plain-text CSV and JSON with input IDs/versions and hashes. Draft/blocked and demo clearly watermarked; no overwrite. Historical exported bytes trace to selected prior version; changes make new version.
3. Academy: existing 45 registered formulas and original synthetic exercises, browse study paths, bookmark, attempts/completion/confidence/notes/review. Use existing contextual Learn dialog; no modification to company facts. Full universal Formula Inspector remains Level 11.
4. Overview: read models for issuer coverage, validation/stale counts, thesis/review dates and selected portfolio exact NAV/coverage/return using explicit dated marks. Do not mix currencies. Navigation and command shortcut route into existing tabs; show honest empty/blocked states. Theme and responsive improvements; report/Academy live tab.
5. Tests: synthetic corporate and bank path, credit, portfolio and macro attachments, report snapshot immutable after revisions, draft/demo warnings, source integrity, academy exercise independence, workspace isolation, migration rollback, dashboard exact totals and 0/1/200 issuer coverage, UI nav/light/dark. Run focused and full pytest, lint/type checks and installed offline smoke, capture real screenshots and PDF evidence.
Commands (repo root):
  unshare -rn env QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q tests/unit/test_level09_academy.py tests/integration/test_level09_research.py tests/e2e/test_level09_ui.py
  QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q
  .venv/bin/ruff check src tests scripts
  .venv/bin/ruff format --check src tests scripts
  .venv/bin/mypy src
  QT_QPA_PLATFORM=offscreen PYTHONPATH=src .venv/bin/python scripts/capture_level09_screenshots.py
  bash packaging/install.sh --python python3.13 --prefix /tmp/vanguard-l09-review-prefix
  unshare -rn env QT_QPA_PLATFORM=offscreen /tmp/vanguard-l09-review-prefix/bin/vanguard-os --workspace demo --data-dir /tmp/vanguard-l09-review-data --smoke
Record actual results, known limits, test traceability, evidence and handoff. No claim independent review before actual review; owner acceptance required.
