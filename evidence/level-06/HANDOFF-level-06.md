# HANDOFF — Level 06 (Credit Analysis)

**Level status:** ACCEPTED by owner on 21 Dec 2026 at 18:49 (UTC+3), message "Accepted".
**Prepared:** 21 December 2026, Asia/Damascus (UTC+3)
**Prior:** Level 05 ACCEPTED by owner at 18:03 the same day. Level 06 plan approved at 18:09 with all 19 defaults.
**This completion:** fills plan gaps (charts, editable inputs, borrower metrics, XLSX, Favorable/Custom, verdict persistence, DSCR 2 dp, Learn menu). Schema v7. Local commits only — **not pushed**.

## Plan and scope

- Plan (approved): plans/level-06.md
- Evidence: evidence/level-06/EVIDENCE.md
- Screenshots: evidence/level-06/screenshots/
- Sample credit memo PDF: evidence/level-06/reports/DEMO-CORP_credit_memo.pdf (4 pages)
- CSV/XLSX traces beside the PDF
- PDF page renders: evidence/level-06/pdfcheck/

## How to try it (demo workspace)

1. Launch VANGUARD OS, open Demo workspace, select DEMO-CORP.
2. Credit → Dossier — HYPOTHETICAL badge; use Edit dossier / loan, Add adjustment / covenant, Rate path, Refinance.
3. Schedule — debt service 21.00 / 19.50 / 18.00 / 16.50; closing ends at 0.00.
4. Coverage — 2026 CFADS ≈ 30.62 (adj 35.62); DSCR display 1.46x / 1.70x (exact in tooltip).
5. Metrics — Level 03 liquidity/leverage/WC/cash generation + interest cover + maturities.
6. Charts — balance, maturities, DSCR path, cash vs debt service.
7. Scenarios → Adverse / Favorable / Custom.
8. Memo — verdict + preview; Credit memo PDF writes PDF+CSV+XLSX.
9. Learn — menu: CFADS, DSCR, Loan schedule.
10. Select DEMO-BANK — Credit shows not designed for banks in Level 06.

## Checks

- 147 pytest passed; ruff check/format clean; mypy clean.
- Schema 7; Integrity ok in footer.

## Limitations (honest)

- No kit credit fixture; terms are labelled synthetic educational.
- Existing debt without schedule stays N/A.
- Omarchy laptop / Wayland / 4 GB RAM: Not run.

## Next

Owner review. If Level 06 looks good, say Proceed for Level 07 plan (Screener and Macro). Do not start Level 07 until approved. Push only when you ask.

## Review fixes after 0abe150

- Charts at 1024x768: the chart view now shrinks to the available height (floor 180 px) instead of forcing the Credit page taller than the viewport. All four charts show their x-axis labels, legend and caption without scrolling, in light and dark. If a window is shorter than the floor, the page scroll area still reaches them. Full-size 1440x900 charts are unchanged.
- Metrics: readable names (Current ratio, Quick ratio, Debt / equity, Liabilities / equity, Net working capital, Operating working capital, Cash conversion, ROA, ROE). Values, units and status unchanged. Internal ids are listed in the view tooltip.
- New screenshots: 42_credit_chart_*_narrow_1024_light.png and 43_credit_chart_*_narrow_1024_dark.png (all four charts).
