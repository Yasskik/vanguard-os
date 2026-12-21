# Owner decision register
No decision here is approved merely because this file exists. Update status with actual owner decision, rationale and date, plus ADR reference.

| ID | Decision | Recommendation | Status |
|---|---|---|---|
| D01 | Brand identity | Adopt wine-red design tokens; original monogram and wordmark pending design approval | OPEN |
| D02 | Desktop stack | Spike Python+PySide6/SQLite; compare only if driver or packaging blocker | OPEN |
| D03 | Pilot issuers | Synthetic corporation first, verified bank from DSE next; owner supplies sources | OPEN |
| D04 | Cost basis | Weighted average or FIFO; one immutable policy per portfolio, choose before ledger production | OPEN |
| D05 | Currency display | Define user default and FX observation/staleness policy; no guessed rates | OPEN |
| D06 | Validation policy | Agree precision-based tolerances and warning severity; no critical bypass | OPEN |
| D07 | Locale | English first, bilingual terminology and Arabic/RTL readiness; full RTL version staged | OPEN |
| D08 | Target device | Record actual Linux/Zorin version, RAM, CPU, display and storage in local benchmark log | OPEN |
| D09 | Package/license | Confirm desktop distribution approach, dependency licensing and offline bundle | OPEN |
| D10 | Data retention | Backup schedule, storage location and external-drive workflow | OPEN |
| D11 | Scope and targets | Validate proposed capacity/performance by prototype; adjust with rationale | OPEN |
| D12 | DSE disclosures | Owner obtains dated original source files and confirms use; no hardcoded current issuer list | OPEN |
| D13 | Financial model definitions | Approve metric registry and verification approach by model; no regulatory compliance assertion | OPEN |

For each decision use templates/ADR.md. Never use undisclosed calculation or market-data substitutes.

## Level 08 owner decisions — 21 December 2026
- D04 resolved: weighted-average cost basis, fixed per portfolio; buy fee increases basis,
  sale fee reduces proceeds; splits preserve aggregate basis. No FIFO in this slice.
- D05 portfolio policy: explicit base currency/regime and exact-date, purpose-specific
  verified FX, default 7-day mark freshness; no silent normalization or carry-forward.
- Return method: exact linked TWR with verified external-flow boundaries or N/A.
- Owner approved Level 07; general debug deferred to project end.

- Level 09 (21 Dec 2026): owner approved integrated research/Academy/command center, explicitly deferring new Arabic glossary and XLSX export. English-first UI; existing functionality retained. Full RTL remains later.
