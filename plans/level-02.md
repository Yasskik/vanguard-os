# VANGUARD OS — Level 02 Plan: Company registry, evidence vault and statement import (Part A)

- **Status:** Proposed plan, awaiting owner approval. Nothing in Level 02 has been implemented.
- **Prepared:** 21 December 2026, about 14:55 (Damascus time, UTC+3).
- **Scope of this step:** Level 02 Part A only (preflight and plan, read-only). Prompt: \`prompts/02_Companies_and_Data_Desk.md\`, section A.
- **Acceptance IDs:** P02-01, P02-02, P02-03, P02-04, P02-05.
- **Owner message (21 Dec 2026):** "I see the UI/UX as very ugly, I want more luxurious look and feel. And proceed with the plan". The second sentence is treated as approval to plan Level 02 only.

## 0. Plain-language summary (read this first)

Level 02 is where the app starts holding real research material, using synthetic examples only for development:

1. **Companies:** a directory of companies (issuers) and their shares (securities), with Arabic and English names, ticker history, sectors, and archive instead of delete.
2. **Evidence vault:** original source files (PDF, Excel, CSV, images) stored as untouched copies, each with a fingerprint (SHA-256) so any change can be detected.
3. **Data Desk:** a staging area where statement figures are entered or imported from CSV/XLSX, previewed, checked, and only then committed by you.
4. **Reconciliation:** simple checks such as "assets = liabilities + equity" and "cash flow adds up to closing cash", with clear differences and no hidden balancing.
5. **Revisions:** a correction creates a new version and keeps the old one.
6. **Backup with attachments:** backups include the original documents, and a restore with a missing or damaged document is rejected.

Two points to know:
- You did **not** explicitly say "Level 01 accepted". Level 01 is still in REVIEW. Confirming that Level 01 is accepted is your decision.
- You said the UI looks ugly and you want a more luxurious look. A separate effort is preparing UI mockups. This plan describes the **structure** of the Companies and Data Desk screens, but does not choose the visual style. The style will follow the mockup you pick.

This is only a plan. No Level 02 code, no UI changes, no installs, no commits, no push.

## 1. Documents read

- \`AGENTS.md\`, \`CURRENT_STATE.md\`, \`PLANS.md\`
- \`prompts/02_Companies_and_Data_Desk.md\`
- \`docs/MASTER_MANDATE.md\`: chapters 08 (M02 Companies), 09 (M03 Data Desk), 24 (M14), 26 (data model), 27–29
- \`docs/ARCHITECTURE_CONTRACT.md\`, \`docs/SECURITY.md\`, \`docs/FINANCIAL_ENGINE_CONTRACT.md\` (relevant parts), \`docs/OPEN_DECISIONS.md\`
- \`docs/ACCEPTANCE_MATRIX.csv\` rows P01-01..P01-04 and P02-01..P02-05
- \`fixtures/README.md\`, \`fixtures/synthetic_corporate_facts.csv\`, \`fixtures/synthetic_corporate_source.md\`, \`fixtures/golden_cases.json\` (G001–G004)
- Level 01 code: \`src/vanguard/infrastructure/migrations/0001_initial.sql\`, backup module; \`evidence/level-01/\`

## 2. Prerequisites and evidence

| Prerequisite | Observed state | Effect |
|---|---|---|
| Level 01 accepted | Level 01 is **REVIEW, not accepted**. Owner message does not say "Level 01 accepted" | **Owner to confirm.** Planning is allowed; Level 02 implementation should wait for this confirmation |
| Workspace, migrations, backup, boundaries exist | Present in \`src/vanguard/\`; schema v1; Level 01 suite 33 passed | Met technically |
| ADR-001, ADR-002 | Approved by owner 21 Dec 2026 14:19 | Met |
| Safe workspace | Local repo clean at \`2b00c39\`; no remote | Met |

Preflight results (read-only, today):
- \`git status\`: "nothing to commit, working tree clean"
- \`git log\`: \`fa2d9c1\`, \`e962e8a\`, \`2b00c39\` (21 Dec 2026, 14:28 Damascus time)
- \`git remote -v\`: no remotes
- \`cd /workspace/vanguard-intake && sha256sum -c MANIFEST.sha256 --quiet\` → exit 0
- Installed in root \`.venv\`: no \`openpyxl\`, no \`pypdf\` (checked by import; both missing). XLSX support needs a dependency decision (see section 13).

## 3. Scope

### In scope (Level 02)
- Issuer and Security records with stable IDs, aliases (Arabic/English), sector, model type, fiscal year-end, currency and basis; effective-dated ticker history; duplicate overlap rejected; archive instead of delete.
- Search including Arabic aliases; company profile and timeline; simple watchlist flag.
- Evidence vault: allowlisted PDF/XLSX/CSV/images; content hash; managed storage path independent of original file name; metadata and source locator (page/section); read-only originals.
- Account taxonomy with mapping versions; source-linked statement revision editor (manual entry first).
- Staged CSV import with preview, column mapping, validation; XLSX import if the dependency is approved.
- Reconciliation checks (balance sheet, cash flow) with tolerance policy; Draft vs Ready rules.
- Revisions and restatements with reason; old facts preserved; invalidation hooks for later levels.
- Source inspector with direct record lookup.
- Backup manifest extended to document bytes and source links; restore into a new workspace verified.
- Safe export of mapped facts with original source references.

### Out of scope
- Financial analysis ratios, charts of statements, reports, forecasts, valuation (Level 03+).
- Portfolio, screener, macro.
- OCR / PDF text extraction (deferred; manual entry supported).
- UI redesign itself: visual style comes from the mockup Yamen chooses; Level 02 only prepares structure.
- Real DSE issuer data.

## 4. Data model and migrations

Current schema is v1 (\`workspace_meta\`, \`schema_migration\`, \`audit_event\`, \`setting\`, \`source_document\`). Proposed **migration v2** adds Level 02 tables only:

| Table | Key columns | Notes |
|---|---|---|
| \`issuer\` | id (UUID), legal_name_en, legal_name_ar, sector, model_type, domicile, listing_status, fiscal_year_end, reporting_framework, reporting_currency, basis, archived_at | Archive, never hard-delete when referenced |
| \`issuer_alias\` | id, issuer_id, alias, language | Arabic search uses normalized alias |
| \`security\` | id (UUID), issuer_id FK, share_class, isin (optional), nominal | Stable even after ticker change |
| \`security_identifier\` | id, security_id FK, exchange, ticker, effective_from, effective_to | Overlap of same exchange+ticker blocked |
| \`watchlist_item\` | security_id FK, added_at | Optional shell |
| \`source_document\` (extend v1) | add size_bytes, media_type, issuer_id FK, publication_date, period, language, source_note, managed_name | Existing v1 columns kept |
| \`document_link\` | id, document_id FK, issuer_id FK, locator note | Source associations |
| \`account_definition\` | id, label_en, label_ar, statement_kind, sign_rule, taxonomy_version | Small starter taxonomy for corporate statements |
| \`account_alias\` | alias, account_id, mapping_version | Unknown aliases stay unmapped and flagged |
| \`period\` | id, issuer_id FK, start_date, end_date, type, scope, basis | |
| \`statement_revision\` | id, period_id FK, source_id FK, revision_no, status (Draft/Blocked/Ready/Superseded), reason, created_at, supersedes_id | Immutable after commit |
| \`fact\` | id, revision_id FK, account_id FK, raw_label, value_text (decimal TEXT, NULL when missing), value_state, scale, currency, denomination, source_locator, verification state | Missing has NULL value; reported 0 stored as "0" |
| \`import_batch\` | id, document_id, status (staged/committed/cancelled), created_at | Staging tracked |
| \`validation_result\` | id, revision_id, check_id, difference_text, tolerance_text, severity | Reconciliation evidence |
| \`stale_marker\` | id, source_revision_id, reason, created_at | Invalidation hook for later levels |

Rules: UUID text IDs, ISO dates, foreign keys enforced, decimal amounts as validated TEXT (ADR-002).

### Migration safety and rollback
- Before migration v2: verified snapshot of the workspace database (existing backup mechanism).
- Migration runs in one transaction with checksum recorded; \`foreign_key_check\` and \`integrity_check\` afterwards.
- If migration fails: rollback, restore snapshot, original workspace remains usable (same approach as Level 01).
- Downgrade is not automatic: to go back, restore the pre-migration snapshot.
- Demo and real workspaces migrate separately.

## 5. Affected files (proposed)

| Path | Purpose |
|---|---|
| \`src/vanguard/infrastructure/migrations/0002_companies_evidence.sql\` | Migration v2 |
| \`src/vanguard/domain/entities.py\` | Issuer, Security, identifier rules |
| \`src/vanguard/domain/facts.py\` | Fact, revision status, value states |
| \`src/vanguard/domain/reconciliation.py\` | Balance sheet and cash-flow checks (pure Decimal) |
| \`src/vanguard/domain/text_normalize.py\` | Arabic alias normalization for search |
| \`src/vanguard/application/companies.py\` | Create/rename/archive/search use cases |
| \`src/vanguard/application/evidence.py\` | Attach source, verify hash |
| \`src/vanguard/application/imports.py\` | Stage, validate, commit, cancel |
| \`src/vanguard/application/revisions.py\` | Corrections and invalidation hooks |
| \`src/vanguard/infrastructure/repositories/*.py\` | SQLite repositories |
| \`src/vanguard/infrastructure/vault.py\` | Managed document storage |
| \`src/vanguard/infrastructure/csv_import.py\` | CSV staging parser (standard library) |
| \`src/vanguard/infrastructure/xlsx_import.py\` | XLSX staging parser (only if openpyxl approved) |
| \`src/vanguard/infrastructure/backup.py\` | Extend manifest with attachments |
| \`src/vanguard/infrastructure/export.py\` | Safe CSV export of mapped facts |
| \`src/vanguard/presentation/companies.py\`, \`data_desk.py\`, \`source_inspector.py\` | Level 02 screens (structure only) |
| \`tests/unit/\`, \`tests/integration/\`, \`tests/e2e/\` | New tests |
| \`tests/fixtures/level-02/\` | Synthetic malformed/edge-case files |
| \`plans/level-02.md\`, \`evidence/level-02/\` | Living plan and evidence after approval |

## 6. Financial integrity rules

- **Decimal from strings:** amounts parsed only from validated text; floats refused; stored as canonical decimal TEXT (ADR-002).
- **Scale kept separate:** the raw value string and declared scale (units/thousands/millions) are stored; no silent rescaling.
- **Missing is not zero:** empty cell → Missing (NULL, state Missing). Reported "0" → "0". "Not applicable" is its own state. Grid shows "Missing", never 0.
- **Mixed units/currencies:** rows with different currency or unknown unit in one statement are flagged; commit to Ready blocked until resolved. No silent FX conversion.
- **Locale numbers:** "1,000" or "1.000,50" are rejected or require explicit mapping choice; never guessed.
- **Provenance:** every committed fact links to a source document (SHA-256) and locator (e.g. B01, I01, C01); missing source blocks Ready.
- **Revisions:** corrections create a new revision with reason; old revisions and facts stay; as-reported and latest-restated views remain selectable.
- **No plugs:** reconciliation shows the difference and tolerance used; differences above tolerance → Blocked; nothing is balanced automatically.
- **Golden checks:** G001 (500 − 300 − 200 = 0, Ready), G002 (501 − 300 − 200 = 1 > 0.01, Blocked), G003 (cash bridge 80 + 70 − 80 + 30 + 0 = 100, difference 0), G004 (NWC 250 − 110 = 140, used later in Level 03).
- Synthetic fixture facts: 53 rows, all "Entered". The Missing-row cases for tests are added as separate synthetic test files, not by editing kit fixtures.

## 7. Security of file handling

- Allowlist by extension **and** content signature: PDF (\`%PDF\`), XLSX (ZIP with expected parts), CSV (text), PNG/JPEG images. Reject others.
- Size limits per file and per import (proposed: 50 MB per document, 20 MB per import file; owner may change).
- Store by hash: \`documents/<sha256[:2]>/<sha256>\`; original file name kept only as metadata. No user-controlled path segments.
- Copy into managed storage; original user file never modified. Stored copy set read-only.
- Duplicate bytes deduplicated by hash; separate source links kept.
- XLSX: never execute macros; reject \`.xlsm\` or macro parts; formula cells are not evaluated; cached values labelled "cached formula result" and flagged; external links ignored.
- CSV export: cells starting with \`=\`, \`+\`, \`-\`, \`@\` are written as literal text with a documented warning (formula-injection safety), while raw values are preserved in a separate export if needed.
- PDF preview: read-only; no embedded links or scripts followed. Preview library is a dependency decision; otherwise "Open with system viewer" is offered and labelled.
- Restore: attachments verified by hash in staging; missing or corrupt attachment rejects restore; path traversal and symlinks rejected.
- Logs avoid document contents.

## 8. UI structure (visual style not locked)

Yamen found the current UI ugly and wants a more luxurious look. A separate effort is preparing mockups. Level 02 screens will use the new design **after** Yamen picks a mockup. Until then, Level 02 builds the screens' structure and behaviour with the current styling, keeping layout code separate from styling (tokens/QSS), so the new look can be applied without rewriting logic.

### Companies screen (structure)
- Left: search box (Arabic and English aliases), sector filter, watchlist filter.
- Centre: companies table (name, sector, model type, currency, fiscal year-end, listing status, archived flag).
- Right: company detail with subviews — Profile, Securities and ticker history, Documents, Timeline. Financials/Valuation/Research subviews labelled Planned.
- Actions: Add company, Edit, Archive, Add security, Record ticker change. Delete blocked when references exist.

### Data Desk screen (structure)
- Top: issuer, period and source selector; "Attach source" action.
- Left/centre: source preview (safe, read-only) where available.
- Centre/right: statement entry grid — raw label, mapped account, amount, scale, currency, locator, state (Missing shown as "Missing").
- Import wizard: choose file → column mapping → preview with validation messages → commit or cancel.
- Revisions panel: revision list, reason for correction, as-reported / latest-restated switch.
- Source inspector: document name, hash, locator, period, unit, state.

All states stay honest: Planned, empty, Draft, Blocked, SAMPLE MODE in demo.

## 9. Implementation sequence (small steps, after approval)

| # | Step | Acceptance | Expected output |
|---|---|---|---|
| 1 | Confirm Level 01 acceptance; confirm dependencies (openpyxl, PDF preview) | — | recorded decision |
| 2 | Migration v2 with snapshot and failure test | P02-01..05 | v1 workspace upgrades; failure leaves it usable |
| 3 | Issuer/Security domain + repositories; ticker history; duplicate overlap rejection; archive | P02-01 | rename keeps security id; duplicate blocked |
| 4 | Arabic/English alias search; profile and timeline | P02-01 | Arabic alias finds issuer |
| 5 | Evidence vault: allowlist, size limits, hash storage, dedup, metadata | P02-02 | same file stored once; unsafe names harmless |
| 6 | Account taxonomy and mapping versions | P02-03 | unknown alias flagged |
| 7 | Manual statement entry with provenance and states | P02-03, P02-04 | Missing vs 0 preserved |
| 8 | CSV staged import: preview, mapping, validation, commit/cancel, atomic rollback | P02-03 | malformed/mixed units rejected; cancel leaves nothing |
| 9 | XLSX staged import (if approved): formula cells flagged, macros rejected | P02-03 | unsupported formulas labelled |
| 10 | Reconciliation checks G001–G003 with tolerance; Draft/Blocked/Ready | P02-04 | golden results match |
| 11 | Revisions, restatements, invalidation hooks | P02-04 | old facts kept; stale marker written |
| 12 | Source inspector lookup | P02-04 | fact → source/hash/locator |
| 13 | Backup with attachments; restore into new workspace; missing/corrupt attachment rejected | P02-05 | hashes match after restore |
| 14 | Safe export of mapped facts with source references | P02-05 | export opens; formula-leading text safe |
| 15 | Companies and Data Desk screens (structure), styled per chosen mockup when available | P02-01..04 | screenshots |
| 16 | Full suite, lint, type check, offline launch, evidence, handoff | all | evidence pack |

## 10. Tests and demo commands (proposed; none run)

| Area | Tests |
|---|---|
| Companies | ticker rename keeps security id; archive preserves references; overlapping duplicate ticker rejected; Arabic alias search |
| Vault | hash stored and verified; dedup; disallowed type rejected; oversized rejected; path traversal/odd names harmless; stored copy unchanged |
| Import | valid synthetic CSV stages and commits atomically; cancel leaves no rows; malformed CSV, missing columns, duplicates, locale numbers, mixed units/currencies rejected or flagged; Missing vs 0 |
| XLSX | formula cells flagged; macro workbook rejected (only if XLSX approved) |
| Reconciliation | G001 Ready, G002 Blocked, G003 difference 0 |
| Revisions | correction creates new revision with reason; old revision unchanged after restart; stale marker created |
| Provenance | every committed fact has source id and locator |
| Backup | backup with attachments restores in new workspace; missing/corrupt attachment rejected |
| Regression | all Level 01 tests still pass |

Proposed commands (repo root):
~~~bash
PYTHONPATH=src .venv/bin/python -m pytest -v -p no:cacheprovider tests
.venv/bin/ruff check src tests
.venv/bin/ruff format --check src tests
PYTHONPATH=src .venv/bin/mypy src tests
unshare -rn xvfb-run -a env QT_QPA_PLATFORM=xcb PYTHONPATH=src .venv/bin/python -m vanguard --smoke --workspace demo --data-dir /tmp/vg-l02
QT_QPA_PLATFORM=xcb PYTHONPATH=src .venv/bin/python -m vanguard --workspace demo --data-dir /tmp/vg-l02
PYTHONPATH=src .venv/bin/python -m vanguard diagnose --workspace demo --data-dir /tmp/vg-l02
~~~

Owner demo (synthetic): add DEMO-CORP, attach \`synthetic_corporate_source.md\`, import \`synthetic_corporate_facts.csv\` with preview, see reconciliation results, commit, correct one value with a reason and see the old revision kept, back up with attachments and restore into a new workspace, try a damaged backup and see it rejected.

## 11. Measurable acceptance criteria

| ID | Criterion | Evidence |
|---|---|---|
| P02-01 | Ticker rename and archive preserve stable security id; overlapping duplicate ticker fails; Arabic alias search works | tests + screenshot |
| P02-02 | Originals immutable; hash dedup; unsafe paths harmless; attachment reopens; locator available | tests |
| P02-03 | Staged import atomic; cancel leaves nothing; Missing vs zero explicit; mixed units and malformed rejected; no macros | tests |
| P02-04 | Revisions preserve original; G001–G003 results; invalid history blocks readiness; corrections invalidate downstream | tests |
| P02-05 | Backup with attachments restores into new workspace; missing/corrupt attachment rejected; references intact | tests |
| Extra | Level 01 regression passes; ruff/format/mypy exit 0; offline launch exit 0 | logs |

## 12. Assumptions and risks

Assumptions:
- Synthetic fixtures only; no real DSE data.
- CSV import works with the Python standard library.
- The UI redesign is separate; Level 02 keeps structure and styling apart.

| Risk | Impact | Mitigation |
|---|---|---|
| Level 01 not confirmed accepted | Rework if Level 01 changes | Ask owner to confirm before Part B |
| XLSX needs \`openpyxl\` (not installed) | Import scope changes | Decide CSV-only first or approve download |
| PDF preview library not installed | No in-app preview | Defer preview; offer system viewer; manual entry |
| Hostile files (macros, huge files, odd names) | Data or security issue | Allowlist, limits, hash paths, no execution |
| Locale/mixed-unit confusion | Wrong numbers | Reject or require explicit mapping; never guess |
| UI changes during Level 02 | Duplicate UI work | Structure-first screens; apply chosen mockup later |
| 4 GB RAM | Slow imports/previews | Bounded parsing, lazy preview, measure; laptop test still Not run |

## 13. Decisions needing Yamen's approval

1. **Level 01 acceptance:** please confirm whether Level 01 is accepted (prerequisite for Level 02 implementation).
2. **This Level 02 plan** and Level 02 Part B execution.
3. **XLSX import:** approve downloading \`openpyxl\` (pinned, hashed), or start with CSV + manual entry and add XLSX later.
4. **PDF preview:** approve a PDF rendering library later, or use the system viewer for Level 02.
5. **Tolerance policy (D06):** proposed absolute tolerance based on source rounding; G002 uses 0.01 in the fixture.
6. **File size limits:** proposed 50 MB per document, 20 MB per import file.
7. **UI mockup choice:** which luxurious design to apply to Companies and Data Desk.
8. **Commits:** local checkpoint commits allowed as in Level 01? No push until finished.

## 14. Not run (with reasons)

- Level 02 implementation and tests: not started; awaiting approval.
- Omarchy laptop check, Wayland, real 4 GB limit: still Not run; no owner results received.
