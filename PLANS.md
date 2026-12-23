# Roadmap and level dependencies

Owner-approved scope must remain consistent with the Master Mandate. Each level ends in a review and a handoff, not automatic advancement. Statuses: NOT STARTED / PLANNED / IN PROGRESS / BLOCKED / REVIEW / ACCEPTED. Acceptance is owner decision.

| Level | Name | Mandate phase | Depends | Runnable evidence |
|---|---|---|---|---|
| 00 | Discovery and architecture spike | 0 | Mandate | ADR and measured spike plan/results, no product claims |
| 01 | Application shell, persistence and core infrastructure | 0 | 00 | Offline launch, safe workspace, DB migration, backup/restore skeleton |
| 02 | Companies and Evidence/Data Desk | 1 | 01 | Import/source mapping/validated revision and safe editing |
| 03 | Historical Financials, Academy and first research report | 1 | 02 | One full source-to-report synthetic corporate dossier |
| 04 | Corporate forecasting and valuation | 2 | 03 | Reconciled forecast, DCF, sensitivities and versioned outputs |
| 05 | Banking and banking valuation | 3 | 04 | Bank-specific KPIs, stress and DDM/residual income |
| 06 | Credit analysis | 2 | 04; after 05 by priority | Debt schedule, unadjusted/adjusted DSCR, memo |
| 07 | Market screener and macro series | 4 | 05 and 06 | Manual observations, currency, comparable peer screens |
| 08 | Portfolio and performance | 4 | 07 | Ledger, NAV, cost basis, external flows, returns |
| 09 | Research workspace, Academy and dashboard integration | 5 | 08, prior modules | Complete authoring/export, study paths and integrated navigation |
| 10 | Hardening, packaging and release | 5 | 09 | Clean offline install, restore, QA and real-device results |

## Notes
- M01 overview foundation begins Level 01, aggregate live data assembled Level 09.
- M02/M03 Level 02; M04 Level 03; M05 Level 04; M06 Level 05; M07 Level 04/05; M08 Level 06; M09/M11 Level 07; M10 Level 08; M12 Level 03/09; M13 Level 03/09; M14 Level 01/10.
- Partial releases must expose only verified capability. No fake functionality. Level 10 can be split into smaller release fixes but not skipped.
- Keep a living implementation plan under `plans/level-XX.md` after approval. Keep evidence under `evidence/level-XX/` (synthetic files only). Do not treat this kit as generated code.

## 0.10.0rc1 source recovery (23 Dec 2026)

Levels 07–09 have subsequent owner acceptance records and review branches. Later Formula Inspector and Opportunity Desk addenda and Level 10B implementation are present in the verified private candidate; the original unpublished plans, later development tests and checkpoint history were not included in that runtime archive. The recovery preserves original source files and available history while documenting evidence and limits. See [release status](docs/guides/RELEASE_STATUS.md) and [original Level 10B scope](packaging/offline-candidate/DEVELOPMENT_SCOPE.md). Final release acceptance remains open; this is not a roadmap or mandate revision.
