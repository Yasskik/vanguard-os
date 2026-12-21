# HANDOFF — Level 05 (Banking and Equity Valuation)

**Level status:** REVIEW — do **not** mark ACCEPTED until the owner says so.  
**Prepared:** 21 December 2026, Asia/Damascus (UTC+3)  
**Prior:** Level 04 ACCEPTED by owner at 17:15 the same day ("Proceed.").

## Checkpoint summary

- Local commits on `/workspace/vanguard-os` (see git log). **No remote. Nothing pushed.**
- App **0.5.0**, schema **v5**, formula registry **1.2.0** (+8 BANK lessons).
- Tests: **110 passed**. `ruff check` / `ruff format --check` on src/tests/scripts clean. `mypy src` clean. Packaging install OK. Offline diagnose + GUI capture OK.

## Artifacts for owner review

- Plan (approved): `plans/level-05.md`
- Evidence: `evidence/level-05/EVIDENCE.md`
- Screenshots: `evidence/level-05/screenshots/` (9 PNGs)
- Sample bank report PDF: `evidence/level-05/reports/DEMO-BANK_bank_report.pdf` (4 pages)
- PDF page renders: `evidence/level-05/pdfcheck/`

## How to try it (demo workspace)

1. Launch VANGUARD OS, open Demo workspace, select **DEMO-BANK**.
2. **Banking → Profile** — NIM 5%, NPL 5%, coverage 75%, CAR 15%, loan/deposit ≈ 1.14x; ROA/ROE N/A (fixture gap).
3. **Stress** — Run stress → Base equity 162 / Adverse 153.36 / Favorable 163.44; CAR forecast Unsupported.
4. **Valuation** (Banking sub-tab or after Bank valuation) — DDM ≈ 83.33 (G018), RI ≈ 109.09 (G019); corporate FCFF blocked.
5. **Valuation tab** (main) on a bank — shows FCFF blocked with mandate reason; use Banking for DDM/RI.
6. **Bank report PDF** — save snapshot; Learn card for CAR.

## Limitations (honest)

- Partial bank fixture — not full statements.
- Stress/valuation demos use labelled synthetic educational inputs.
- Omarchy laptop / Wayland / 4 GB RAM: **Not run**.

## Next

Owner review. If Level 05 looks good, say "Proceed" for Level 06 plan (Credit Analysis). Do not start Level 06 until approved.
