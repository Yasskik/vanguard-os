# Release status and source provenance

[Documentation home](../../README.md) · [Verification evidence](../../evidence/recovery-0.10.0rc1/README.md)

## Candidate identity

| Field | Value |
| --- | --- |
| Application | VANGUARD OS |
| Runtime | 0.10.0rc1 |
| DB schema | 12 |
| Formula registry | 1.6.0 |
| Opportunity model | 1.0.0 |
| Original archive | VANGUARD-OS-0.10.0rc1-linux-x86_64.tar.gz |
| Archive SHA-256 | e05e15ee0bd176752313867fa90d814cd72b93dbe8d29aa05b4bb234bc3722a7 |
| Recovery base | 5cbf458deacc22d4b758e6e7e71165e7c0ec01a6 (Level 09 review) |
| Target | x86-64 Omarchy/Arch Linux |
| Status | Review candidate; not final production release |

The original repository's main was at Level 06 (`291e5ea00295d2b3f28371744da8f37afe80f26b`). Levels 07–09 existed as successive review branches. The original, later unpublished development checkout and acceptance patch mentioned in the private bundle were not available during recovery. The latest candidate source was therefore recovered from `app/vanguard/` in the exact SHA-256 verified private archive and applied on top of the existing Level 09 history. Fixtures in the bundle and existing repository match. The recovered app files were verified against the bundle and kept unchanged; project metadata was synchronized with the runtime version. Installer source and original bundle metadata were preserved separately. The original 265 MB archive and third-party binary wheels are deliberately not published here.

This is a **source reconstruction**, not a claim that the original unpublished commits, post-Level-09 development tests, build generator, all evidence or dependency vendor artifacts have been recovered. Preserve the original private artifact. New documentation and recovery check script are distinct from the original application files.

## Historical implementation levels

| Level | Scope | Status |
| --- | --- | --- |
| 00–06 | Architecture, app foundation, evidence, historical financials, forecasts, banking, credit | Owner accepted, existing history |
| 07 | Market and macro/screener | Owner accepted with limitations; `233bc65503381e7746ad87bb13a7b54a3db64cd7` |
| 08 | Portfolio and performance | Owner accepted with limitations; `461ad143bdd0e2974bc83cb5d5667634e4b5c1d2` |
| 09 | Research, Academy, dashboard integration | Owner accepted with limitations; `5cbf458deacc22d4b758e6e7e71165e7c0ec01a6` |
| Later addenda | Formula trace and Investment Opportunity Desk | Present in verified candidate (schema 11/12); original later acceptance records not fully available |
| 10B / 0.10.0rc1 | Settings/recovery hardening and private offline distribution | Review; final gate remains open |

The private candidate's [development scope](../../packaging/offline-candidate/DEVELOPMENT_SCOPE.md) records approval of its bounded QA/build plan, and references a previously accepted Level 12 checkpoint. This guide preserves that claim as archive metadata, not a substitute for missing original acceptance evidence. Publishing source is not equivalent to accepting the final release.

## Current verification

The original archive SHA and internal manifest matched. The hash-pinned offline installer was run in a disposable user home on Debian Linux with system CPython 3.13.5, glibc 2.41, PySide6/Qt 6.12.1 and Qt offscreen. The bundled eight runtime wheels installed successfully and built-in synthetic smoke exited successfully. A fresh focused recovery check confirmed exact synthetic opportunity return/spread, trace serialization and immutable archive, database integrity, opportunity snapshot verification and real/demo separation.

Level 09 historical full suite reported 181 passed; do not infer that number for the recovered source. The candidate runtime archive does not include pytest/Ruff/mypy wheels or unpublished later test files. Full candidate regression, static checks and native/network instrumentation were not repeated during this recovery. Real device, Wayland graphical usability, full 4 GB hardware/load testing and independently validated real research pilot are not verified. See the [recovery evidence](../../evidence/recovery-0.10.0rc1/README.md).

## Known limitations and open gates

- No live data, authentication, broker or cloud sync; input reports and observations manually.
- Formula Inspector coverage is broad, not every legacy calculation; traces explicitly disclose partial capture.
- Opportunity model is forward scenario comparison, not historical backtest, advanced risk analysis or an executable trading proposal.
- English UI; full Arabic glossary/RTL/new XLSX additions remain deferred.
- Actual target hardware, independent financial method review, security assessment, licensing assessment and real DSE case acceptance remain open.
- Plain SQLite/local backups are not encrypted by the app. Follow safe storage and redaction practice.
- No explicit public source license; no public binary release authorized by the archived candidate. The original package includes third-party dependency metadata and notices; see [security/license notes](../../packaging/offline-candidate/SECURITY_AND_LICENSES.md). Review and authorize redistribution terms before distributing compiled dependencies.
- AI-assisted implementation and documentation; no claim of production readiness, GIPS/accounting/regulatory compliance, investment certification or verified risk-free use.

## Owner acceptance checklist

- [ ] Verify and install the original archive on Omarchy/Arch in a normal Wayland session.
- [ ] Verify all tabs in Demo at actual 1024×768/laptop resolution, keyboard, light/dark theme, charts and reports.
- [ ] Exercise the Formula Inspector and Opportunities with synthetic examples; compare exact values independently.
- [ ] Test safe backup and recovery into a separate root, and verify original data remains untouched.
- [ ] Run the complete candidate regression with recovered or reconstructed additional tests, static checks, monitored offline runtime and independent review.
- [ ] Run real DSE pilot locally; inspect report, reconciliation, source linkage and assumptions.
- [ ] Resolve outstanding security/licensing and distribution rights.
- [ ] Record explicit review decision; only then change release-gate status.

Use the existing [release gate](../RELEASE_GATE.md) and [acceptance matrix](../ACCEPTANCE_MATRIX.csv). Do not mark a gate passed solely because this file exists.
