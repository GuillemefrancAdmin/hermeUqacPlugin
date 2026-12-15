## Context

Hermes has no « delegate only » mode for the chat agent. Its tools for handing work over are `delegate_task` (background subagents of the same model, results return to the chat) and Kanban cards (run by a profile's worker). Checked in `hermes-agent/`:

- `delegate_task` subagents are built with `skip_context_files=True` and no SOUL.md (`agent/subagents/spawn.py`), so a « never work » rule in SOUL.md does not reach them.
- A subagent never gets a tool its parent lacks (`agent/subagents/toolsets.py`, `_expand_parent_toolsets`), and never gets `clarify`, `memory`, `delegate_task` or `desktop_project`.
- Kanban workers and cron jobs of the default profile do load SOUL.md (`agent/system_prompt.py`, `_identity_parts`).

## Decisions

- **Instructions, not tool removal.** Removing terminal/file/web tools from the default profile would also remove them from its subagents and its Kanban workers, so nothing could do the work. The rule lives in `SOUL.md`.
- **Exception for Kanban cards and cron jobs.** Without it a default-profile worker would refuse its own card and re-delegate forever.
- **Project kickoff stays in the chat agent.** Its steps need `desktop_project` and the user's approval for AGENTS.md, which subagents cannot have; the analysis was already delegated.
- **Short vs long.** Short work → `delegate_task` (result in the same chat). Long work, research and project tasks → a Kanban card, so the board shows it and the user can follow it.
- **French in the subagent's context.** Subagents do not see SOUL.md, so the chat agent puts language and naming rules in `context`.

## Risks

- The small local model may still use a tool directly. Mitigation: numbered rules, explicit list of what it may do, « même pour juste vérifier ».
- A Kanban card without a valid assignee never runs: the rule names `researcher` and `default`.
