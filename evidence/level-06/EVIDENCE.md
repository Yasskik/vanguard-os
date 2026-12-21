# Level 06 Evidence — Credit Analysis

**Status:** REVIEW (awaiting owner acceptance) — do not mark ACCEPTED
**Prepared:** 21 December 2026, Asia/Damascus (UTC+3)
**App:** VANGUARD OS 0.6.0 · Schema v7 · Registry 1.3.0
**Plan:** plans/level-06.md (approved 21 Dec 2026 18:09 UTC+3, all 19 defaults)

## What was delivered

- Schema v6 credit tables + v7 additive owner_verdict on credit_dossier (0007_credit_verdict.sql), with tested rollback.
- Loan schedule engine (Decimal-only): equal principal, annuity, interest-only, balloon, grace, rounding, variable-rate path, fees.
- CFADS / DSCR engine: unadjusted and adjusted side by side; period alignment; zero/missing debt service → N/A; incomplete adjustments skipped.
- Demo: DEMO-CORP hypothetical loan (60 XTS, 4 annual, 10%, equal principal). Debt service 21 / 19.50 / 18 / 16.50; 2026 DSCR ≈ 1.458… (display 1.46x).
- UI: Credit tab live with Dossier / Schedule / Coverage / Metrics / Charts / Scenarios / Memo; Base · Adverse · Favorable · Custom; Edit dossier / loan; adjustments, covenants, rate path, refinance dialogs; banks → not designed for banks in Level 06.
- Charts (QtCharts): loan balance over time, debt maturities by year, DSCR path, cash vs debt service — Private Bank flat look (burgundy/brass/green/slate, no gradients).
- Borrower metrics: Level 03 liquidity, leverage, working capital, cash generation + derived interest cover + debt maturity list; missing → N/A.
- Credit memo: A4 PDF (setResolution 150) + CSV + XLSX trace; HYPOTHETICAL on every page; owner verdict persisted and printed.
- Academy: CREDIT.CFADS, CREDIT.DSCR, CREDIT.SCHEDULE Learn menu (registry 1.3.0).
- Display: DSCR 2 dp on screen and PDF; exact value in tooltip / storage.

## Acceptance matrix (evidence populated; status for owner)

| ID | Claim | Evidence |
|---|---|---|
| P06-01 | Schedule, CFADS/DSCR, dossier label, schema | PASS (unit + integration + UI) |
| P06-02 | DSCR G020/G021, unadjusted/adjusted, refinance-only-when-entered, scenario notes | PASS (unit + Favorable/Custom) |
| P06-03 | Hypothetical memo on every page; PDF layout; Credit tab e2e; XLSX label | PASS (integration + e2e + pdfcheck) |

## Commands and results (this completion)

- QT_QPA_PLATFORM=offscreen pytest -q → 147 passed
- ruff check / ruff format --check → exit 0 (112 files)
- mypy src → exit 0 (77 source files)
- scripts/capture_level06_screenshots.py → exit 0

## Artifacts

- Screenshots: evidence/level-06/screenshots/ (27 PNGs)
- Sample credit memo: evidence/level-06/reports/DEMO-CORP_credit_memo.pdf (4 pages)
- Trace: evidence/level-06/reports/DEMO-CORP_credit_memo.csv and .xlsx
- PDF page renders: evidence/level-06/pdfcheck/
- Handoff: evidence/level-06/HANDOFF-level-06.md

## Visual review notes

- Coverage DSCR shows 1.46x / 1.70x; PDF page 3 matches.
- Charts render flat line/bar series; missing debt-service years noted as gaps.
- Memo preview and owner verdict visible; PDF page 4 carries the verdict.
- Narrow 1024: action buttons wrap; no clipped button text reported by capture.
- Dark mode readable; Source Inspector period can still kiss the footer (pre-existing shell density).
- Edit form captured as standalone dialog PNG.

## Limitations (honest)

- No kit credit fixture; demo uses labelled hypothetical terms on DEMO-CORP.
- Existing borrower debt without a schedule stays N/A.
- Refinance is recorded when entered; full dual-facility schedule merge is minimal.
- Omarchy laptop / Wayland / 4 GB RAM: Not run.
- Interactive human visual sign-off: Not run.

## Agent continuity

AGENTS.md remains canonical. Pointers: CLAUDE.md, GEMINI.md, .github/copilot-instructions.md, .cursorrules.

## Review fixes after 0abe150

- Charts at 1024x768: the chart view now shrinks to the available height (floor 180 px) instead of forcing the Credit page taller than the viewport. All four charts show their x-axis labels, legend and caption without scrolling, in light and dark. If a window is shorter than the floor, the page scroll area still reaches them. Full-size 1440x900 charts are unchanged.
- Metrics: readable names (Current ratio, Quick ratio, Debt / equity, Liabilities / equity, Net working capital, Operating working capital, Cash conversion, ROA, ROE). Values, units and status unchanged. Internal ids are listed in the view tooltip.
- New screenshots: 42_credit_chart_*_narrow_1024_light.png and 43_credit_chart_*_narrow_1024_dark.png (all four charts).
