# HANDOFF — Level 07: Manual Market, Screener and Macro Intelligence

**Status:** ACCEPTED by owner on 21 December 2026. Owner: “Push to GitHub. I approve the build. We will do a general debug at the end of the project.” Independent review not run; known gaps retained.
**Prepared:** 21 December 2026 (Asia/Damascus).
**Parent:** Level 06 owner-accepted, main checkpoint `291e5ea00295d2b3f28371744da8f37afe80f26b`.
**Plan:** `plans/level-07.md`; evidence `evidence/level-07/EVIDENCE.md`.

## Owner demo
1. Open a copy of the Demo workspace, Screener. Choose as-of 2025-12-31,
   fiscal end 2024-12-31. Both bank and corporate observations appear; peer
   statistics are excluded for mixed models. Choose Corporate: price 132,
   shares 10, market cap 1320, P/E 11x, book/share 80, dividend/share 3.
   One eligible peer means no median or percentile. A test adds an independent
   second synthetic corporation and checks median 13 and ranks 0 and 1.
2. Select P/E cell: exact substituted formula and operand references in inspector.
   Change as-of to 2026-01-15 with a 7-day threshold: the price is stale.
   Try peer bars/scatter, save/load filter, column chooser and CSV.
3. Observations: choose a series. Record dated sourced observation; duplicate
   rejected. Explicit Revise with reason retains original; Revisions shows history.
   CSV/XLSX imports require header observed,released,value,scale,source,verified
   (reason optional). Use exact decimal text for workbook values; formulas rejected.
4. Macro: choose Demo CPI, as-of 2026-01-15. FX/CPI calculator, base 2024-12-31,
   target 2025-12-31, amount 100 gives 120 (analytical only).
   Choose Demo FX, as-of 2025-12-31, amount 100: forward 200, reverse 50.
   Multiple FX definitions are never silently substituted.
5. Denomination events: supply fictional factor 0.01 and clearly distinguish
   old/new regimes. 1000 old -> 10 new. No real-world Syrian policy inferred.
6. In Valuation run the corporate base scenario. In Macro choose Demo policy
   rate, click a verified observation, Scenario input, select corporate scenario,
   provide rationale and explicitly confirm replacement of interest-rate
   assumptions for all forecast years. Refresh Valuation; old revision preserved.
7. Click Learn Metric for a market calculation or an FX/CPI result to see the
   registry lesson. Registry 1.4.0, app 0.7.0, schema 8.

## Important boundaries
- The source snapshot was reconstructed from exact GitHub blob IDs at the accepted
  checkpoint; the local checkout did not contain full history or prior binary evidence.
  Changes are intended as an overlay on the complete original Git repository.
- Runtime remains offline; no new dependencies. Stored observations are not
  execution prices or investment recommendations.
- No bank stress scenario linkage, FX sensitivity in forecast, issuer-reported
  restatement comparison screen, or automatic holdings adjustments implemented.
  These remain review gaps; manually sourced split/rights records are retained,
  not applied to holdings. Price type is expressed in the series definition and
  market/session, rather than a separate price-type enumeration. No intraday time
  field. Saved screens include the current filters; layout column visibility is
  session-local. Numeric threshold and custom tag filters are not yet present.
- Source citation text + imported digest/row are retained; original import file
  is not copied into the existing evidence vault.
- A real Omarchy/Arch Wayland machine, 4 GB ceiling and owner human verification
  are still Not run. No Level 08 implementation or main update.

Next: Level 08 preflight and bounded plan/cost-basis approval. Retain the listed gaps for the owner-requested final general debug. No main push without explicit authorization.
