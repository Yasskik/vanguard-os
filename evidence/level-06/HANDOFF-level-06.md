# HANDOFF — Level 06 (Credit Analysis)

**Level status:** REVIEW — do **not** mark ACCEPTED until the owner says so.  
**Prepared:** 21 December 2026, Asia/Damascus (UTC+3)  
**Prior:** Level 05 ACCEPTED by owner at 18:03 the same day. Level 06 plan approved at 18:09 with all 19 defaults.

## Plan and scope

- Plan (approved): `plans/level-06.md`
- Evidence: `evidence/level-06/EVIDENCE.md`
- Screenshots: `evidence/level-06/screenshots/`
- Sample credit memo PDF: `evidence/level-06/reports/DEMO-CORP_credit_memo.pdf` (4 pages)
- PDF page renders: `evidence/level-06/pdfcheck/`

## How to try it (demo workspace)

1. Launch VANGUARD OS, open Demo workspace, select **DEMO-CORP**.
2. **Credit → Dossier** — HYPOTHETICAL badge; demo loan 60 XTS, 4 years, 10%, equal principal.
3. **Schedule** — debt service 21.00 / 19.50 / 18.00 / 16.50; closing ends at 0.00.
4. **Coverage** — 2026 CFADS ≈ 30.62 (adj 35.62); DSCR ≈ 1.458050x / 1.696145x.
5. **Scenarios → Adverse** — fixed-debt-service note; CFADS scaled.
6. **Credit memo PDF** — HYPOTHETICAL on every page; Learn card for DSCR.
7. Select **DEMO-BANK** — Credit shows "not designed for banks in Level 06".

## Limitations (honest)

- No kit credit fixture; terms are labelled synthetic educational.
- Existing debt without schedule stays N/A.
- Omarchy laptop / Wayland / 4 GB RAM: **Not run**.

## Agent continuity

`AGENTS.md` remains canonical. Pointers: `CLAUDE.md`, `GEMINI.md`, `.github/copilot-instructions.md`, `.cursorrules`. README explains the level workflow and check commands.

## Next

Owner review. If Level 06 looks good, say "Proceed" for Level 07 plan (Screener and Macro). Do not start Level 07 until approved. Push only when you ask (this handoff was prepared with local commits only).
