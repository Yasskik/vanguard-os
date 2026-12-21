# Level 05 Evidence — Banking and Equity Valuation

**Status:** REVIEW (awaiting owner acceptance)  
**Date:** 21 December 2026 (Asia/Damascus, UTC+3)  
**App:** VANGUARD OS 0.5.0 · Schema v5 · Registry 1.2.0  
**Repo:** `/workspace/vanguard-os` (local only; **no remote; nothing pushed**)

## Owner approvals recorded this step

| Item | When (Asia/Damascus) | Message |
|---|---|---|
| Level 04 ACCEPTED | 21 Dec 2026, 17:15 | "Proceed." |
| Level 05 plan + all 20 recommended defaults APPROVED | 21 Dec 2026, 17:23 | "Proceed" (Part B) |

Level 04 acceptance was recorded in `CURRENT_STATE.md` and `docs/ACCEPTANCE_MATRIX.csv` (P04-01..P04-04 → ACCEPTED) the same way Level 03 was recorded in commit `5ce6263`. Plan copied to `plans/level-05.md`.

## What was built

- **Schema v5** additive migration `0005_banking.sql`: bank_profile, bank_mapping_evidence, bank_stress_run, bank_valuation_input, bank_valuation_run, bank_peer_input, bank_snapshot. Tested snapshot rollback (v4 ← .pre-migrate).
- **Bank taxonomy** accounts added to DEFAULT_TAXONOMY; labelled **demo bank loader** reads `fixtures/synthetic_bank_facts.csv` unchanged (fixture lacks importer columns; source_note preserved; currency as printed XTS).
- **Banking metrics engine** (Decimal-only): NIM, ROA, ROE, fee contribution, cost-to-income, NPL, coverage, loan/deposit, CAR, Tier 1, funding mix, liquidity. Missing → N/A; book equity never substitutes for CAR (G017); net-loan NPL denominator → Blocked; no hardcoded prudential thresholds.
- **Educational stress** (one projected year): Base / Adverse / Favorable with labelled synthetic assumptions (plan §5.1). Impairment hits profit once; equity bridge reconciles; CAR forecast Unsupported without modelled RWA.
- **Bank valuation:** constant and multi-stage DDM; residual income with explicit terminal RI; P/B and P/E only when aligned; Ke owner-entered and labelled **cost of equity (Ke)** (never WACC). Corporate FCFF **blocked for banks by default**.
- **UI:** Banking tab live (Profile / Stress / Findings / Valuation); Valuation tab shows FCFF block for bank issuers. Private Bank look. Academy Learn cards for BANK.* formulas.
- **Bank report:** A4 PDF snapshot (`setResolution(150)`) + CSV/XLSX trace. Layout regression test mirrors Level 04.
- **Golden G013, G014, G018, G019** + hand-calc stress + multi-year DDM 64.492985 covered in unit tests.
- **No new dependencies.** Offline runtime; missing ≠ zero; provenance; no Buy/Hold/Sell; no currency conversion.

## Acceptance IDs P05-01..P05-04

| ID | Coverage | Result on box |
|---|---|---|
| P05-01 | Bank profile, raw labels, unsupported metrics N/A, non-bank message, Islamic mapping needs evidence | PASS (unit + integration + e2e) |
| P05-02 | G013–G017, loan/deposit 1.142857, definitions/averages, no thresholds | PASS (unit) |
| P05-03 | Stress Base/Adverse/Favorable hand-calc; no double loss; CAR forecast unsupported | PASS (unit + integration) |
| P05-04 | G018=83.333333, G019=109.090909; Ke≤g Blocked; FCFF blocked; Ke labelled | PASS (unit + e2e) |

## Commands and observed results

```
QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q
→ 110 passed (exit 0)

.venv/bin/ruff check src tests scripts → exit 0
.venv/bin/ruff format --check src tests scripts → exit 0 (97 files)
.venv/bin/mypy src → exit 0 (69 source files)

bash packaging/install.sh --prefix /tmp/vanguard-l05-prefix → installed 0.5.0
unshare -rn … diagnose → schema v5, integrity ok
Offline GUI smoke (offscreen capture script) → exit 0
```

## Artifacts

- Screenshots: `evidence/level-05/screenshots/` (11 PNGs: profile/stress/valuation/findings light & dark, narrow 1024, Valuation-tab FCFF block, narrow 1024 dark profile and stress)
- Sample bank report: `evidence/level-05/reports/DEMO-BANK_bank_report.pdf` (4 pages)
- PDF page renders: `evidence/level-05/pdfcheck/page-1.png` … `page-4.png` (visually inspected; not squashed)
- Capture script: `scripts/capture_level05_screenshots.py`

## Fixture-gap effects (DEMO-BANK)

- Fixture has 8 FY2025 metric rows only (no full income statement, equity, dividends, shares, price, multi-period).
- Therefore on the demo bank: **ROA, ROE, cost-to-income, fee contribution, funding mix, liquidity, trends, per-share** show **N/A**.
- Stress and valuation demos use **labelled synthetic educational assumptions**, not reported facts.
- Currency displayed as printed (**XTS**); issuer reporting currency remains USD (no conversion).

## Visual review notes

- KPI N/A values show "N/A" with reason in tooltip (avoids overflow from Level 05 first review).
- Action buttons use FlowLayout so "Bank report PDF" is not clipped at 1024 px.
- Fixed in the review-fix pass below: PDF page 1 notes wrap fully; narrow 1024 labels and notes wrap instead of using ellipsis.

## Review fixes (21 December 2026, after internal visual review)

Level 05 stays **REVIEW**. Local commits only; no remote; nothing pushed.

1. **Bank report PDF header:** the section subtitle is now right-aligned in the header band on all 4 pages, so it no longer overlaps the "VANGUARD OS" wordmark.
2. **Bank report PDF page 1:** the "Status / note" column wraps each note onto extra lines and the row grows to fit, so every note is fully readable (no right-edge cut).
3. **Action buttons:** "Run stress", "Bank valuation", "Bank report PDF" and "Learn" show their full labels at 1440 and 1024 px (FlowLayout; checked by geometry test and visually).
4. **Narrow 1024 KPI strip:** wraps to 3 × 2 cards; all values (5.00%, N/A, 75.00%, 1.14x, 15.00%) and labels (including COVERAGE and LOAN / DEPOSIT) are fully visible. The Formula Inspector status text wraps inside the panel.
5. **Dark mode stress table:** Adverse values use the theme's light red (#F08A8F) instead of dark red, readable on the dark surface.
6. **Valuation tab, bank FCFF block:** demo DDM/RI shown as 83.33 and 109.09 (display only; stored precision unchanged).
7. **Loan/deposit display:** 1.14x instead of 1.142857x; full precision stays in the tooltip / inspector. The bank valuation table and PDF also show DDM/RI to 2 decimals.
8. **Context bar currency:** shows the currency printed on the stored facts (XTS for DEMO-BANK) instead of the issuer record's USD, with a tooltip explaining the difference. Nothing is converted.
9. **Profile table:** labels and source notes are no longer truncated at normal width. At 1024 px the identifier columns wrap after underscores and all six columns, including Period and Source note, fit without horizontal scrolling; the columns refit when the table viewport is resized.

Tests added: PDF header-overlap check, PDF right-edge clipping check, page-1 note completeness check, and a Banking layout test at 1440×900 and 1024×720 (button widths, KPI value/label fit, 1.14x display, XTS context currency, profile columns fit viewport).

Checks after fixes: full pytest **115 passed**; `ruff check .` clean; `ruff format --check .` clean; `mypy src` clean.

Remaining limits: at 1024×720 the narrow window shows only the first profile/stress rows without scrolling (the page and tables scroll vertically); narrow identifier labels wrap after underscores (e.g. "average_ / earning_ / assets").

## Not run

- Omarchy / Arch Wayland laptop check
- Real 4 GB RAM limit
- Interactive human visual sign-off
- Real DSE bank report pilot (owner-entered later)

## Level status

**REVIEW** — do **not** mark Level 05 ACCEPTED until the owner says so.
