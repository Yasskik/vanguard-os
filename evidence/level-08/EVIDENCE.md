# Level 08 evidence — Portfolio ledger, performance and formula trace
Status: **ACCEPTED by owner; independent review deferred**, 21 December 2026.
Parent: Level 07 owner-accepted, published on `level-07-review` as `233bc65503381e7746ad87bb13a7b54a3db64cd7`. Main unchanged at `291e5ea00295d2b3f28371744da8f37afe80f26b`.
Approved design: `plans/level-08.md`, decisions D04–D05; version 0.8.0, schema 9, formula registry 1.5.0 (45 lessons). Synthetic only.

## Actual verification
- Regression: 171 passed in 204.68 s, after portfolio, risk and formula inspector implementation. Subsequent targeted changes were checked separately, including as-of snapshot lineage and PDF exposure sections.
- Offline focused run: 17 passed in 1.98 s (portfolio plus corporate calculation substitution); additional final focused GUI/shell/PDF check: 23 passed in 39.55 s, in `logs/final-focused.txt`.
- Ruff lint and format (131 files), mypy (88 source files): clean.
- Offline installer copied existing pinned dependencies; desktop entry validates. Installed smoke in disconnected network namespace: 0.578 s start, 125048 KiB peak RSS (build box, not laptop).
- Schema 8→9 failure injection preserves data, successful restart, actual/demo isolation; backup restoration preserves event ledger and snapshot hash.
- Seven screenshots captured by real offscreen Qt, 1440×900 light/dark and 1024×768. Narrow table scrolls horizontally; dense chart labels may elide. Owner interactive verification and target hardware Not run.
- Actual generated three-page PDF and matching JSON/CSV are under `reports/`. PDF text extraction and rendered page inspected; final human layout review pending.
- No production data, live prices, automatic investment recommendation, or new dependency.

## Independent hand arithmetic — synthetic XTS
| Value | Expected and observed |
|---|---:|
| Opening cash | 2000 |
| Buy 10 × 100 + 10 fee | 1010 basis |
| Buy 5 × 120 + 5 fee | 605 additional basis |
| Sale 6 × 130 − 6 fee | 774 cash |
| Weighted average sold basis | 646 |
| Local realized gain | 128 |
| Remaining units and basis | 9; 969 |
| Remaining cash | 1159 |
| Marked holding 9 × 130 | 1170 |
| Complete NAV | 2329 |
| Net contributions | 2000 |
| Total P&L | 329 |
| Exact TWR from 2025-12-27 to 30 | 16.45% |
| Reconciliation | quantity difference 0, cash difference 0 |

## Requirement evidence
P08-01 and P08-02: unit and integration test ledger replay, duplicate conflict, reversal, split, fees/dividend, FX, actual/demo separation and no short/overdraft.
P08-03: exact observations, missing/stale/date/regime gating, partial coverage and unsupported events.
P08-04: complete reconciled TWR boundaries, withdrawal, dividend/internal events, date-matched total-return benchmark, gaps withheld rather than filled.
P08-05: portfolio E2E and immutable hash, CSV/JSON/PDF, backup+restore tests.
New formula explanation uses authoritative runtime operands; core Corporate Financials and portfolio; universal rollout and investment opportunity comparison remain later levels.

See handoff for known gaps and review steps. These checks do not constitute independent review, GIPS compliance, or investment advice.
