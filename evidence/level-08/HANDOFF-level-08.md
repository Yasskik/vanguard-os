# HANDOFF — Level 08
**Status: ACCEPTED by owner, 21 Dec 2026.** Owner authorized push and proceeding to Level 09 after bounded-plan approval.
Level 07 published https://github.com/Yasskik/vanguard-os/tree/level-07-review at commit 233bc65503381e7746ad87bb13a7b54a3db64cd7. Main remains unchanged.
Level 08 publication authorized on separate `level-08-review` atop that checkpoint; no main push.

## Owner demo
1. Open a copy of the demo workspace; Portfolio is now an implemented top-level tab. Select Synthetic cash-equity portfolio, start 2025-12-27 and as-of 2025-12-30. NAV 2329, P&L 329, net contributions 2000, TWR 16.45% (synthetic XTS).
2. Click the info button next to NAV or TWR. The exact runtime substitution, result, input IDs, dates and status appear. Select a holding and open its weighted-average formula. Ledger: select sale and inspect cost basis and realized gain.
3. Switch chart between holding allocation and dated NAV. Risk: grouped issuer, sector, currency and class exposure; calendar-month returns and drawdown unavailable when exact evidence is absent.
4. Ledger supports CSV preview, atomic confirm, duplicate idempotency, append-only reversal, cash/equity/ETF events (no margin). Enter source and date; unsupported/review entries qualify NAV. Statement reconciliation shows synthetic cash and unit lines matching.
5. Performance: test external deposits, verified before/after flow values, total-return benchmark. Without complete evidence return N/A. Change the as-of date to 2026-01-15; stale marks block full NAV.
6. Reports: freeze snapshot, then export PDF, CSV or JSON. Later mark revisions do not mutate a frozen snapshot. Backup preserves the ledger and report.
7. Financials: click ⓘ on ROE or other headline metric; runtime facts substitute into the symbolic formula and full source references appear. The exact substituted expression is also in the global inspector.
8. Switch to actual workspace; no synthetic portfolio is seeded. Back up before migrating real data.

## Boundaries and final general debug backlog
- Level 07 gaps remain in its handoff. No new dependencies or runtime access; only offline, single-account per portfolio, cash equity/ETF (no derivatives, margin or broker execution). Cash transfers across accounts are external on each portfolio.
- Decimal ledger WAC; explicit dated price and portfolio-purpose FX; seven-day staleness limit as approved. No carry-forward. No complete mark, no full NAV. Exact TWR requires manual sourced flow boundaries; no approximation. Sampled NAV/drawdown (not daily return index) and month endpoints only; limited to 40 historical samples/60 monthly intervals. Benchmark must match dates, currency/regime and total-return basis. No risk/volatility assumption.
- Statement reconciliation is manual; CSV only for transaction batch import. Original broker/source file not copied to the vault automatically; source text preserved. No automated corporate action entitlement/rights, only explicit verified splits.
- Formula substitution currently covers corporate Financials results and portfolio calculations, not every metric from all tabs. Unmatched symbolic tokens are explicitly retained with named operands listed. Full universal Formula Inspector planned Level 11; equal-capital stock, metals, Treasury, cash comparison planned Level 12 per owner addendum. No prediction of future return from historical TWR.
- The narrow screen uses horizontal table scrolling and chart labels can elide. Dense large portfolio UI, full keyboard interaction and owner visual signoff remain final QA. Actual target 4GB Omarchy/Arch Wayland machine not tested.
- All changes use reconstructed source snapshot of the verified main commit, not a complete history clone; publish L08 delta atop true Level07 branch. Preserve independent review, project release and prior gaps for final general debug.
