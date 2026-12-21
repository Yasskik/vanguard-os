# Level 09 evidence — Integrated research, Academy and command center
Status: **ACCEPTED by owner**, 21 December 2026 (“All approved, proceed”). Separate review branch publication authorized; independent review and target-device tests remain pending.
Parent: Level 08 owner-accepted, verified published as `461ad143bdd0e2974bc83cb5d5667634e4b5c1d2` on `level-08-review`. Main unchanged at `291e5ea00295d2b3f28371744da8f37afe80f26b`.
Approved design: `plans/level-09.md`. Owner deferred new Arabic glossary and XLSX export. App 0.9.0, schema 10, registry 1.5.0 (45 existing formulas), synthetic only.

## Actual verification
- Regression: 181 passed in 303.85 s, begun before final visual/source appendix refinements. Final offline focused run after those refinements: 15 passed in 42.52 s (10 Level 09 and 5 shell checks). Earlier prerequisite/legacy: 17 passed in 24.95 s.
- Ruff lint and format (144 files); mypy (97 source files): clean.
- Offline installed build: pinned existing packages, valid desktop entry; disconnected network namespace smoke ready in 0.760 s, 130044 KiB peak RSS, build-box measurement only.
- Schema 9→10 migration and injected failure preserve prior setting and version; backup/restore preserves immutable PDF/CSV/JSON bytes and snapshot hash, actual workspace contains no demo thesis/learning attempts.
- Actual generated two-page synthetic portfolio PDF loaded with QPdfDocument, with PDF preview modal and extracted exact values. Rendered pages inspected. Six actual Qt screenshots include 1440×900 light/dark and 1024×768 dark.
- New report artifact: synthetic NAV 2329 XTS, net external contributions 2000, P&L 329, exact TWR 0.1645, realized gain 128, drawdown N/A. Source observation ID, date/release, price 130 and source text printed; report Qualified due to sparse risk evidence and no counterevidence.
- No new dependencies, no runtime internet, no production data, no recommendation.

## Requirement evidence
P09-01: integration tests of 0, 2 and 200 issuers; dashboard matches dated portfolio NAV/TWR and incomplete stale marks; attention and routes; persisted date filters.
P09-02: actual source-linked authoring across equity/bank, credit, portfolio, macro. Bank stress/valuation, credit schedules, calculation-run source/record lineage and ownership tests. Immutable PDF/CSV/JSON plus SHA-256 manifest; draft and demo labels, explicit owner verdict, date/coverage and blocked evidence gates, PDF preview. Versioning and restore tested; exact model references captured, no independent re-computation.
P09-03: all 45 original registry exercises match expected fixtures, non-finite numeric input rejected, fraction-percent answer interpreted explicitly. Nine paths with guided transfer challenges; correct/attempt history, confidence, review date and notes isolated from facts and other workspaces. Contextual Learn existing registry actions preserved; complete universal formula substitutions later.
P09-04: integrated tabs, command center navigation, theme, search and actual screenshots including narrow Academy; old module regression checks passed. Full human interactive and high-DPI visual pass pending target device. New glossary/XLSX deferred by owner.

See HANDOFF for known limitations. No independent review or compliance claim.
