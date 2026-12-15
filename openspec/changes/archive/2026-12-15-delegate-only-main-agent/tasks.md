## 1. Main agent instructions

- [x] 1.1 `profiles/default/SOUL.md`: current live text plus the « Délégation » section
- [x] 1.2 `scripts/Deploy-HermesCustom.ps1` copies it to `%LOCALAPPDATA%\hermes\SOUL.md` (with backup)

## 2. Kickoff skill and template

- [x] 2.1 `skills/project-kickoff/SKILL.md`: part B never in the chat; « Task asked for in the chat » runs in the background; drop step B0 and the chat reply step
- [x] 2.2 `skills/project-kickoff/templates/AGENTS.md`: same rule

## 3. Specs and docs

- [x] 3.1 Delta specs (main-agent, project-analysis, project-kickoff, project-tasks, repository-layout, custom-distribution); `openspec validate delegate-only-main-agent --strict`
- [x] 3.2 Reference tables: `hermes-deployment` steps table, `repository-layout` layout table and copied-files line; README and AGENTS.md mention the main agent's SOUL.md

## 4. Deploy and verify

- [x] 4.1 PowerShell parser check of the deploy script; run it; the live SOUL.md matches the repo and a backup exists
- [x] 4.2 Commit, secret scan, push to `origin main`; archive the change
