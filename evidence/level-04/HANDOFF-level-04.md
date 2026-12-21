# HANDOFF — Level 04 (Forecasting and Corporate Valuation)

**Level status:** REVIEW — do **not** mark ACCEPTED until the owner says so.  
**Prepared:** 21 December 2026, Asia/Damascus (UTC+3)  
**Prior:** Level 03 ACCEPTED by owner at 16:43 the same day ("Proceed").

## Checkpoint summary

- Local commits on `/workspace/vanguard-os` (see git log). **No remote. Nothing pushed.**
- App **0.4.0**, schema **v4**, formula registry **1.1.0** (+4 CORP lessons).
- Tests: **74 passed**. Ruff + mypy clean. Packaging install OK. Offline diagnose + GUI smoke OK.

## Artifacts for owner review

- Plan (approved): `plans/level-04.md`
- Evidence: `evidence/level-04/EVIDENCE.md`
- Screenshots: `evidence/level-04/screenshots/` (6 PNGs: light/dark/narrow)
- Sample valuation PDF: `evidence/level-04/reports/DEMO-CORP_valuation_snapshot.pdf` (4 pages)
- PDF page renders: `evidence/level-04/pdfcheck/`

## How to try it (demo workspace)

1. Launch VANGUARD OS, open Demo workspace, select DEMO-CORP.
2. **Financials → Forecast** — Base scenario, assumptions with provenance, 5-year projection. FY2026 cash ≈ 107.62, FCFF ≈ 24.05.
3. **Valuation** — owner WACC 10% (sourced), g 3%, Gordon TV, EV bridge, value/share, sensitivity heatmap (N/A cells hatched), Learn cards. Save snapshot PDF to workspace `reports/`.

## Not run

- Omarchy/Arch Wayland on the 4 GB laptop
- Peak memory under a hard 4 GB cap
- Owner interactive visual sign-off

## Next

Owner reviews screenshots, sample PDF, and evidence.  
If Level 04 looks good, say **Proceed** to accept Level 04 and prepare the Level 05 plan (or name the next level).  
Do **not** start Level 05 until approved.
