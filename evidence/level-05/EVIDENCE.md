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

- Screenshots: `evidence/level-05/screenshots/` (9 PNGs: profile/stress/valuation/findings light & dark, narrow 1024, Valuation-tab FCFF block)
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
- PDF page 1 Status/note column may truncate long definitions at the right edge (content still correct; not the Level 04 squash bug).
- Narrow 1024: long account labels and source notes use ellipsis; full text on hover where set.

## Not run

- Omarchy / Arch Wayland laptop check
- Real 4 GB RAM limit
- Interactive human visual sign-off
- Real DSE bank report pilot (owner-entered later)

## Level status

**REVIEW** — do **not** mark Level 05 ACCEPTED until the owner says so.
