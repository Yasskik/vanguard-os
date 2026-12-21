# VANGUARD OS — Coding Agent Development Kit
**Version 1.0 — 21 December 2026 | Project foundation, not implemented application**

## Start here (owner)
1. Create a private, empty Git repository named `vanguard-os` locally. Keep actual brokerage statements, company documents, databases, exports and secrets outside the source tree. Extract this archive into the repository root; the mandate PDF is included for reference. Review `docs/OPEN_DECISIONS.md`.
2. Open that repository in your coding agent. Provide the short **orientation prompt** in `PROMPTS.md`. The agent must inspect the repository and prepare a plan, without altering application code. Approve an architecture/stack decision only after the spike plan is sensible.
3. Run **one development level at a time** using `prompts/00_...` then `01_...` etc. Ask the agent to execute only the named level; accept implementation only after observed evidence and an independent review.
4. Save the finished level's evidence, status, ADRs and acceptance matrix in the repo. Review the diff, run the app on your Zorin laptop and verify the critical tasks. Commit a known-good checkpoint (you approve commits/merges). Start a fresh conversation for the next level if helpful.
5. The kit is a baseline. Do not feed all files to every prompt. The agent should read the root contract, status, current level and only the relevant supporting docs.

## Contents
| File | Role |
|---|---|
| AGENTS.md | Persistent repository rules; concise and authoritative |
| CLAUDE.md | Thin pointer for Claude Code; other agents can use AGENTS.md explicitly |
| PLANS.md | Level dependency graph and completion criteria |
| PROMPTS.md | Orientation, phase execution, verification, independent audit, remediation, handoff and continuation prompts |
| CURRENT_STATE.md | Durable session memory; initially NOT STARTED |
| docs/MASTER_MANDATE.md & original PDF | Full product specification; Markdown aids search/context |
| docs/OPEN_DECISIONS.md | Register unresolved owner approvals |
| docs/ARCHITECTURE_CONTRACT.md | Local-first candidate stack, boundaries, storage, packaging and recovery |
| docs/FINANCIAL_ENGINE_CONTRACT.md | Numeric semantics, provenance, calculation status and methodology |
| docs/DESIGN_SYSTEM.md | Visual identity and usability/visual QA |
| docs/SECURITY.md | Threat model, offline controls and sensitive data handling |
| docs/SOURCEBOOK.md | Official references and research rationale |
| docs/ACCEPTANCE_MATRIX.csv | Starter requirements-to-test traceability; initially Not run |
| docs/RELEASE_GATE.md | Owner's release checklist |
| prompts/00–10 | 11 sequential master prompts, each with scope and observable acceptance |
| fixtures/* | Synthetic numerical expectations and small source-linked sample observations |
| templates/* | ADR, module implementation plan, review, handoff, bug and source-evidence forms |

## How to supervise with little programming knowledge
Ask for a **working demonstration, not a feature count**. At each level inspect the app, challenge one edge case, open the export and check the test log. Ask the agent to show actual command output and test names, not simply say "all tests passed". Do not ask the same session to grade its own implementation without review; use another fresh review session when available, with a clean diff and no permission to edit until you choose remediation. Save changes in small commits; if a regression appears, you can compare or restore without rebuilding.

## Target build sequence
The levels intentionally divide the original mandate's six broad phases into implementation-sized gates. They do not change the product scope. Level 0 plans and experiments; Level 1 builds the platform foundation. The first issuer slice is completed at Level 3. Bank analysis is a high-priority use case; its dedicated models follow verified shared infrastructure. Full offline release is Level 10.

## Data and privacy
Development tools may need an internet connection to obtain approved packages; runtime VANGUARD OS must not. Never feed personal brokerage data or private documents to a cloud coding agent unintentionally. Use the synthetic fixtures to develop and test. Bring real Damascus data into the installed local app yourself. The demo and live workspaces must be physically or logically isolated and clearly labelled.

## Authority
The user's approved mandate and explicit decisions govern. This kit operationalizes that mandate; it does not certify calculations, a technology stack, or local law. When a conflict or unresolved high-impact decision arises, stop and ask the owner. Examples are not investment recommendations. No app, dependency install, test suite or investor analysis has been executed by this kit.
