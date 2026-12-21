# Master prompt controls (copy/paste)

## 1 — Orientation (first session or new agent; read-only)
> You are the engineering agent for VANGUARD OS. Read AGENTS.md, CURRENT_STATE.md, PLANS.md, docs/MASTER_MANDATE.md, docs/OPEN_DECISIONS.md and the selected level. Inspect the repository and git status. Describe your understanding of the product, its hard constraints, the current verified state, any contradiction, and the next bounded deliverable. Identify missing decisions and evidence. Do not modify files, install anything, commit, push, publish or access private external data. Return a proposed plan and stop for approval.

## 2 — Plan a selected level
> Prepare implementation plan for Level [XX] using prompts/[matching-file]. Review the current repo and last accepted handoff. Map tasks to acceptance IDs in docs/ACCEPTANCE_MATRIX.csv; specify expected code paths, migrations, tests, safety and offline verification, a rollback/checkpoint plan, and a manual demo I can perform. List assumptions and questions. Do not implement yet. Stop after the plan.

## 3 — Execute an approved level
> I approve the plan for Level [XX] only, subject to AGENTS.md and prompts/[matching-file]. Build the smallest complete vertical slice that satisfies the selected requirements. Write or extend regression tests before/alongside code, run actual checks, repair issues without masking failures, and update the status and evidence log. Use synthetic data only. Do not start the next level. Do not commit/push, publish, deploy, install dependencies or access external data unless separately authorized. At completion report observed evidence and any limitation.

## 4 — Verification prompt
> Verify Level [XX] against the approved plan, acceptance matrix and mandate. Inspect the actual diff; run focused and full tests plus build, smoke, and offline checks appropriate to this level. Demonstrate the user journey with synthetic fixtures; inspect screens/reports and verify values against source records. Provide exact commands, exit codes, test counts, output paths and observed results. Distinguish passed, failed, skipped/not run, and not implemented. Do not mark the level accepted; I will decide.

## 5 — Independent audit (fresh agent)
> Review only Level [XX] changes against known-good base [commit] and the acceptance IDs. Read AGENTS.md, current plan, relevant contracts and handoff. Do not edit code. Prioritize financial correctness, state/provenance, data loss, offline guarantees, security boundaries, misleading UI, missing tests and migration safety. Challenge expected results independently; don't trust prior claims or existing tests without inspection. Cite concrete file paths/line locations, severity, reproduction and impact, proposed minimal fix. Report checked/unverified scope, and recommended ACCEPT/BLOCK with reasons. Run safe tests only on disposable synthetic data.

## 6 — Remediation
> Implement only the agreed fixes from the independent audit [findings IDs]. Preserve unaffected behavior. Add a failing regression for each reproduced bug when practical. Re-run the impacted and full suite. Update evidence and matrix. No unrelated refactor or new features. Stop for another review.

## 7 — Handoff and checkpoint
> Prepare Level [XX] handoff using templates/HANDOFF.md. Record approved requirements, actual diffs, migration and app versions, exact test/build/manual demo evidence, known issues and blocked checks. Update CURRENT_STATE.md and acceptance matrix truthfully. Provide short owner verification instructions and a draft commit message; do not commit until I approve. Do not start another level.

## 8 — Resume after context reset
> Read AGENTS.md, CURRENT_STATE.md, PLANS.md and the latest handoff, then inspect current git status. Identify the last verified checkpoint and compare with actual code/test state. Do not assume previous chat memory or that plans were executed. Continue only the explicitly approved remaining work. If the checkpoint or approval is ambiguous, ask me.

## 9 — Disputed formula or new financial metric
> Stop feature implementation for this metric. Write a proposed formula registry entry, definitions and units, sign/period/currency/scope rules, denominator/missing behavior, references and two independent hand-calculated fixtures (including failure case). Identify industry eligibility and limitations. Do not apply a change to previously finalized report snapshots. Ask owner approval before activating the formula.

## 10 — When a feature is proposed
> Evaluate [feature] against the mandate and current level. State user benefit, scope, data needs, privacy and backward compatibility, alternatives, tests, risks and expected impact. Recommend defer/accept as a new ADR but do not alter release scope without my approval.
