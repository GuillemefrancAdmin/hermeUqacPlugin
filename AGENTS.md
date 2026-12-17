# AGENTS.md — hermeUqacPlugin

Read this first if you are a coding agent working in this repository.

## What this project is

The owner's customisations of **Hermes Agent** (Nous Research's desktop AI agent, Windows Store build), kept under version control and installable on other PCs. The installed Hermes is under `C:\Program Files\WindowsApps\...` (read-only, replaced by every app update). A copy of the Hermes source, with its history, is in `hermes-agent/` (git subtree of NousResearch/hermes-agent at the installed release tag): read it to learn APIs, and edit or build it only for changes a plugin, skill, profile or setting cannot make. Hermes runs the skills and plugins of this repository directly, through folder links from its home (`%LOCALAPPDATA%\hermes`).

What the customisations do, in one line each:

- **Main agent** (`profiles/default/SOUL.md`): the chat agent never works itself; it delegates every task to a subagent or a Kanban worker and reports the result.
- **Project kickoff** (`skills/project-kickoff`): « crée un projet sur X » → folder, SourceBook notebook, Kanban board, AGENTS.md, then a background research card.
- **Researcher agent** (`profiles/researcher`): a Hermes profile that runs research cards and writes a sourced, French `ANALYSIS.md` and audio briefing.
- **DO specialist** (`profiles/specialistedo`, `skills/redaction-do-da`): a Hermes profile that writes and checks Québec RI opportunity and business cases (DO/DA); its knowledge base stays in the `agentSpecialisteDo` project folder.
- **Projects Hub** (`plugins/projects-hub`): a third-party plugin, customised so each project page shows its Kanban board as status columns with card details and right-click actions.
- **Settings** (`settings/config-set.txt`): long timeouts for the local model and Kanban pacing, for both profiles.
- **Installer** (`scripts/Install-HermesCustom.ps1`): sets all of this up on another PC.

## The specs are the source of truth

`openspec/specs/<capability>/spec.md` says what the setup must do. Read the relevant ones before changing anything:

| Spec | Read it when |
|---|---|
| `repository-layout` | You add, move or link any file; you wonder where something goes |
| `change-workflow` | Always, before any change: order of work, commits, pushing |
| `hermes-deployment` | Your change must reach the running Hermes (deploy, gateway restart, checks) |
| `security-and-privacy` | Always: secrets, approval gates, actions reserved to the user |
| `runtime-environment` | You need to know the platform, model, services and limits |
| `project-kickoff`, `project-tasks`, `project-analysis` | You change the kickoff skill or how agents use Kanban |
| `main-agent` | You change the chat agent's instructions (`profiles/default/SOUL.md`) |
| `researcher-agent` | You change the researcher profile |
| `do-specialist-agent` | You change the DO specialist profile or its skill |
| `projects-hub-workspace` | You change the Projects Hub plugin |
| `hermes-settings` | You change `settings/config-set.txt` |
| `project-folders` | You touch how project folders are named or filled |
| `custom-distribution` | You change the installer, deploy script or packs |

Project-wide constraints are also in `openspec/config.yaml` (`context:`).

## How to make a change

1. Behaviour change → start an OpenSpec change (`/openspec-propose "<idea>"` or `openspec new change <name>`); fix-only edits may skip it.
2. Edit files **in this repository only**. Never edit Hermes's installed code or the copies under `%LOCALAPPDATA%\hermes` (except through the scripts). Edits to `hermes-agent/` carry a `local patch <yyyy-MM-dd>` comment.
3. Check syntax: `node --check` (copy `.js` to `.mjs` first), Python `ast.parse`, PowerShell parser.
4. Deploy and verify as `hermes-deployment` says (gateway restart only when no Kanban card is running, unless the user says otherwise).
5. Commit only your files, scan for secrets, push to `origin main`. Archive the OpenSpec change.

## Hard rules

- No secrets anywhere: never print, commit or copy keys, tokens, passwords or hashes; do not read `.env`, `auth.json`, `credentials/`.
- Never disable or work around Hermes approval prompts (e.g. for `AGENTS.md` files in projects).
- Text produced for the user by Hermes agents is **French**; repository docs and specs are **English**.
- Files created in project folders are named in **camelCase** (except AGENTS.md, ANALYSIS.md, DECISIONS.md, README.md).
- Write agent instructions for a **small local model**: numbered steps, fixed limits, one call per expensive tool, explicit stop.
- Scripts target **Windows PowerShell 5.1**.
- Leave other people's uncommitted edits alone; report them.

## Useful commands

```powershell
hermes skills list; hermes plugins list                  # is everything loaded?
hermes kanban boards list                                # running cards (check before a restart)
hermes -p default gateway restart                        # refuses while sessions are live; --yes interrupts
.\scripts\Deploy-HermesCustom.ps1                        # copy both SOUL.md files and the Projects Hub page
openspec list --specs; openspec validate --specs --strict
git subtree pull --prefix=plugins/projects-hub https://github.com/Efendiminati/hermes-projects-hub main
git subtree pull --prefix=hermes-agent https://github.com/NousResearch/hermes-agent.git <tag>   # new Hermes release
```

Logs: `%LOCALAPPDATA%\hermes\logs\agent.log`, `errors.log`. Hermes source: `hermes-agent/` in this repository (the installed copy, read-only, is the second folder of `hermeUqacPlugin.code-workspace`).
