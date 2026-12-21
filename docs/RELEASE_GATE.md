# Owner release decision checklist
For every item mark PASS / FAIL / NOT RUN / N/A with test/evidence path, actual platform and reviewer. N/A requires documented reason. A critical failed or untested gate blocks declared release scope.
- [ ] Approved ADRs, scope and level handoffs. Current status and requirement/test traceability accurate.
- [ ] Clean installation on named target (Zorin/Linux first; Windows only if run/tested). Pinned packages/license inventory, safe build, no secrets. Verify exact artifact hash and instructions.
- [ ] Network disconnected/monitored: launch, import and enter data, calculate, chart, Academy lesson, report and backup. No runtime network attempts in observed scope.
- [ ] Financial: all golden fixtures and additional independent examples, statement reconciliation, invalid denominator, periods/currencies, stale status, valuation terminal and bridge, bank eligibility, credit, portfolio flows/marks. No unsupported automatic investment advice.
- [ ] Data: source file/hash and immutable revisions, duplicate/idempotency/foreign keys, audit and restatement lineage; demo/real separation.
- [ ] Recovery: interrupted write/import, corrupt archive, backup snapshot + manifest, restore in fresh copy, migration rollback; verify last good workspace.
- [ ] Security: safe bounded imports and export text, path containment, no macro/script execution, private log and repo scan, vulnerability/known issue review.
- [ ] Design: actual screenshots at target window size/dark/light/zoom/keyboard, no clipping or fake controls, charts and reports match inputs and readable grayscale.
- [ ] Performance: measured reference dataset/hardware; record times vs approved targets, limits and failure modes.
- [ ] Actual end-to-end: complete synthetic corporate and bank dossiers, screener and macro observations, portfolio example, final report and Academy exercise. Owner runs a verified DSE source-based pilot separately; no personal docs in repository.
- [ ] Release artifacts include package, source/commit, tests and logs, manual/migrations/backups, formula registry, licenses, checksums, known issues and AI-assisted development disclosure.
- [ ] Owner accepts or blocks explicitly. No unsupported feature presented as available.

**Never call a prototype production-ready, tested on a platform not exercised, certified, GIPS compliant, or legally compliant without evidence.**
