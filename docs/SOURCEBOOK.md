# Research sourcebook — why this kit is structured this way
Reviewed 21 December 2026. These are links/research notes for the coding agent and owner, not a bundled copy of copyrighted documents. Consult exact version-specific docs during development; the installed application must never depend on these sites. Research guidance is adapted in project-specific language.

## Agent execution
1. [OpenAI — Iterating Development Workflows with Codex](https://developers.openai.com/cookbook/examples/codex/iterating-development-workflows-with-codex): durable guidance, plans, scoped prompts, real verification and phase handoffs. This kit separates rules, roadmap, level prompts, evidence and status.
2. [OpenAI — Run long horizon tasks with Codex](https://developers.openai.com/blog/run-long-horizon-tasks-with-codex): repository state and feedback loops are more useful than one enormous instruction. Agent must build/run/observe/fix and persist status.
3. [OpenAI — Rethinking skills and prompts](https://developers.openai.com/blog/rethinking-skills-and-prompts-for-gpt-6-astra): avoid repetitive or bloated instructions; load relevant context for the task.
4. [Anthropic — Claude Code best practices](https://www.anthropic.com/research/claude-code-best-practices): inspect, plan, implement, verify against clear targets. Use a fresh review session when available.
5. [GitHub — Repository custom instructions](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/add-custom-instructions/add-repository-instructions): explicitly supply repository conventions and build/test commands. If using another agent, adapt the root contract to its supported mechanism, not duplicate conflicting instructions.

## Engineering
6. [Python decimal](https://docs.python.org/3/library/decimal.html): decimal representation, rounding contexts, signals; use for authoritative finance instead of unreviewed binary float. Test special values, overflow and boundaries.
7. [SQLite PRAGMA](https://www.sqlite.org/pragma.html): foreign key enforcement can depend on connection settings; explicitly enable/verify; check integrity and constraints on validation.
8. [SQLite Backup API](https://sqlite.org/backup.html): consistent live database snapshot; complement with referenced attachment manifest and restore tests.
9. [Qt for Python docs](https://doc.qt.io/qtforpython-6/), [deployment guide](https://doc.qt.io/qtforpython-6/deployment/index.html), [pyside6-deploy](https://doc.qt.io/qtforpython-6/deployment/deployment-pyside6-deploy.html): validate framework, platform requirements, packaging and actual pinned versions at spike. Review applicable licenses.
10. [pytest fixtures](https://docs.pytest.org/en/stable/how-to/fixtures.html) and [parametrization](https://docs.pytest.org/en/stable/how-to/parametrize.html): isolate reusable data/workspaces; run broad edge-case coverage from independently calculated fixtures.

## Security
11. [NIST SP 800-218](https://csrc.nist.gov/pubs/sp/800/218/final): integrate secure development practices in lifecycle; verify, protect artifacts and respond to defects, rather than one last-minute audit.
12. [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): validate uploaded/imported types, safe paths and filenames, bounded resource processing. Adapt to local documents, not web-specific deployment.
13. [OWASP CSV Injection](https://community.owasp.org/attacks/CSV_Injection): imported strings can become spreadsheet formulas on export; mitigation is viewer-dependent. Build spreadsheet-safe typed exports and tests.

## Financial methodology / current project
14. Original VANGUARD OS mandate and its appendix (included). V2.1 correction requirements referenced there remain important. 
15. [IFRS IAS 29 overview](https://www.ifrs.org/issued-standards/list-of-standards/ias-29-financial-reporting-in-hyperinflationary-economies/): distinguish analytical adjustment from accounting restatement; no automatic applicability claim.
16. [IMF Financial Soundness Indicators 2019 Guide](https://www.imf.org/en/-/media/files/data/2019/2019-fsi-guide.pdf): clarify bank indicators; use issuer-specific definitions and applicable disclosures.
17. [Aswath Damodaran — valuing financial service firms](https://pages.stern.nyu.edu/~adamodar/pdfiles/val3ed/c21.pdf): reason for equity-focused bank valuation.
18. [GIPS handbook for asset owners](https://www.gipsstandards.org/standards/gips-standards-for-asset-owners/gips-standards-handbook-for-asset-owners/): methodology concepts for external flow handling and time-weighted returns, no compliance claim.

## Owner-specific primary source policy
For actual Damascus issuer work, gather dated original issuer/official exchange financial disclosures, audit reports, capital/share notices, price/volume observations and economic series. Record local copy, publication and period dates, scope, currency and denomination. Do not use a model's memory or internet snippet as a verified financial fact; do not ship a hardcoded current universe. The coding agent needs synthetic data, not your personal broker statements.
