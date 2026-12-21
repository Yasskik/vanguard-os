# HANDOFF — Level 04 (Forecasting and Corporate Valuation)

**Level status:** **ACCEPTED by owner** on 21 Dec 2026 at 17:15 (UTC+3) — owner message "Proceed."  
**Prepared:** 21 December 2026, Asia/Damascus (UTC+3)  
**Prior:** Level 03 ACCEPTED by owner at 16:43 the same day ("Proceed").

## Checkpoint summary

- Local commits on `/workspace/vanguard-os` (see git log). **No remote. Nothing pushed.**
- App **0.4.0**, schema **v4**, formula registry **1.1.0** (+4 CORP lessons).
- Tests after review fixes: **78 passed**. `ruff check .`, `ruff format --check .` and `mypy src` clean. Packaging install OK. Offline diagnose + GUI smoke OK.

## Artifacts for owner review

- Plan (approved): `plans/level-04.md`
- Evidence: `evidence/level-04/EVIDENCE.md`
- Screenshots: `evidence/level-04/screenshots/` (8 PNGs: light/dark/narrow, incl. narrow Forecast and its scrolled view)
- Sample valuation PDF: `evidence/level-04/reports/DEMO-CORP_valuation_snapshot.pdf` (4 pages)
- PDF page renders: `evidence/level-04/pdfcheck/`

## How to try it (demo workspace)

1. Launch VANGUARD OS, open Demo workspace, select DEMO-CORP.
2. **Financials → Forecast** — Base scenario, assumptions with provenance, 5-year projection. FY2026 cash ≈ 107.62, FCFF ≈ 24.05.
3. **Valuation** — owner WACC 10% (sourced), g 3%, Gordon TV, EV bridge, value/share, sensitivity heatmap (N/A cells hatched), Learn cards. Save snapshot PDF to workspace `reports/`.

## Review fixes applied (status stays REVIEW)

- Snapshot PDF squashed-text blocker fixed (`setResolution(150)` missing → 1200 dpi default); PDF regenerated and every page checked visually; regression test added.
- Narrow 1024×720 Valuation buttons and card labels no longer clipped.
- Heatmap: consistent row-label colour, negative cells red, dark-mode heatmap on dark surface.
- Forecast assumptions shown rounded (full precision in tooltip); duplicate "(Base)" removed from heading and PDF cover.
- Forecast tables stack when narrow so no columns are clipped.
- Capture script lint fixed.

Details: "Review fixes" section in `evidence/level-04/EVIDENCE.md`.

## Not run

- Omarchy/Arch Wayland on the 4 GB laptop
- Peak memory under a hard 4 GB cap
- Owner interactive visual sign-off

## Next

Owner reviews screenshots, sample PDF, and evidence.  
If Level 04 looks good, say **Proceed** to accept Level 04 and prepare the Level 05 plan (or name the next level).  
Do **not** start Level 05 until approved.
