## Why

The owner wants the main Hermes agent (the default profile, the one in the chat) to never do work itself: it should hand every task to another agent and report the result. Today it does tasks in the chat (« Tâche faite dans le chat »), can run the project analysis in the chat on request, and its instructions (`SOUL.md`) are not version-controlled.

## What Changes

- New `profiles/default/SOUL.md`: the main agent's instructions, under version control, copied to `%LOCALAPPDATA%\hermes\SOUL.md` by `Deploy-HermesCustom.ps1`. It keeps the current text and adds a « Délégation » section: the agent is an orchestrator; short work goes to a `delegate_task` subagent, long work, research and project tasks to a Kanban card (researcher or default); it summarises results, relaunches at most once, and reports failures instead of doing the work.
- The rule does not apply when the default profile runs a Kanban card or a cron job: it is then the delegated agent.
- **BREAKING (behaviour)**: « fais l'analyse ici » no longer runs the analysis in the chat; a project task asked for in the chat is unblocked (or created ready) for a background worker instead of being done in the chat.
- `skills/project-kickoff/SKILL.md` and its AGENTS.md template follow the same rule (part B never in the chat; no « En cours dans le chat » step).

## Capabilities

### New Capabilities

- `main-agent`: the default profile's chat agent delegates all work and only routes, asks, and reports.

### Modified Capabilities

- `project-analysis`: the analysis never runs in a chat.
- `project-kickoff`: no « analyse in the chat » option.
- `project-tasks`: work asked for in the chat is run by a background worker, not done in the chat.
- `repository-layout`: the deploy script also copies the default profile's SOUL.md.
- `custom-distribution`: same, for the deploy requirement.

## Impact

- The live `%LOCALAPPDATA%\hermes\SOUL.md` is replaced (backup in `backups`); it applies to new chat sessions (`/new`).
- AGENTS.md files of existing projects keep the old « Tâche faite dans le chat » line; the SOUL.md rule takes priority. They are not edited (writes to AGENTS.md need the user's approval).
- Every chat task now waits for a subagent or a Kanban worker, so replies are slower.
