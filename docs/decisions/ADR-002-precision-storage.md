# ADR-002: Precision and storage policy
- Status: **Approved**
- Date and owner approval: drafted 21 December 2026 (Damascus time, UTC+3). **Approved by owner** on 21 December 2026 at 14:19 (owner message approving the two decision records).
- Requirement/level: P00-01 (Level 00); FINANCIAL_ENGINE_CONTRACT; plan v2 section 15

## Context and constraints
Financial values must stay exact, traceable and never silently changed. Binary floating point cannot represent many decimal amounts exactly. Missing data must never become zero. SQLite has no native decimal type; its REAL type is binary floating point.

## Options and evidence
| Option | Assessment |
|---|---|
| REAL (float) columns | Rejected: binary rounding; cannot preserve reported decimals exactly |
| Scaled integers | Possible only where a fixed scale is guaranteed; needs per-value scale tracking |
| Canonical decimal TEXT | Chosen: exact round-trip of the reported decimal string; readable; validated on read and write |

Spike evidence (`spikes/level-00/evidence/logs/storage_demo.txt` and pytest, 26 passed):
- `1471.428571428571` stored as TEXT (`typeof = text`) and read back as `Decimal('1471.428571428571')`, equal and identical string.
- Round-trips tested for `0.222222222222`, `-80`, `0`, and a 32-significant-digit value.
- Float input refused; `1e5`, `NaN`, `Infinity`, `abc`, empty, `01`, `1,000` refused.
- Missing rows display "Missing"; reported zeros display "0"; a CHECK constraint rejects Missing rows that carry a value.
- Foreign keys on for every connection; invalid source reference rejected.
- Commit persists after reopen; forced failure inside a transaction plus ROLLBACK leaves no partial write.
- Snapshot with SQLite backup API and SHA-256 manifest; restore into staging with hash compare; corrupt, truncated, missing-manifest and path-traversal manifests rejected; failed restore does not touch the original.

## Decision (Proposed)
1. Arithmetic uses `decimal.Decimal` built only from validated strings or ints, never from floats.
2. Amounts, quantities, prices and rates are stored as canonical decimal **TEXT**, validated on write and read. Never REAL.
3. Scaled integers only where a fixed scale is guaranteed, documented per table.
4. Keep the raw reported value string, declared scale, currency, unit, period, scope and source locator.
5. Explicit value state: Missing, Not applicable, Entered, Review, Verified, Invalid, Superseded. Reported 0 is stored as 0. Charts show gaps for missing points.
6. No plugs: differences are shown with the tolerance used; differences above tolerance block Ready.
7. Provenance: every fact links to a source document (SHA-256), locator, state and revisions.
8. Dates as ISO 8601 text; IDs as opaque UUIDs (production).
9. `PRAGMA foreign_keys = ON` on every connection; schema version in `PRAGMA user_version`; migrations run in transactions.
10. Backups use the SQLite backup API plus a SHA-256 manifest; restore verifies into a staging folder before replacing anything.

## Consequences
- Comparisons and sums happen in Python Decimal, not in SQL numeric operators on TEXT.
- Sorting numeric TEXT in SQL would be lexical; queries that sort by value must sort in Python or use a documented helper.
- Slightly larger storage than integers; acceptable for a research workstation.

## Validation and rollback
- Tests: `spikes/level-00/tests/test_spike_storage.py` (26 passed, exit 0). Production will re-implement these rules in `src/` with its own tests.
- Rollback: schema changes go through versioned migrations with a verified snapshot taken first.

## Follow-up and unresolved issues
- D06 tolerance policy needs owner approval.
- Chart drawing converts Decimal to float only for pixel positions; stored and displayed values stay exact. Production should keep this separation.
