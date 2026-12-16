## Why

The owner keeps two kinds of projects, UQAC projects and private projects, and wants the agent to ask which one a new project is.

## What Changes

- `skills/project-kickoff/SKILL.md` step A0: the first question is always « projet UQAC ou projet privé ? », with no recommendation, asked even when the user says « sans questions » (then as the only question), skipped only when the request already says it. « vas-y » never answers it.
- The type (`UQAC` or `Privé`) goes into the Cadrage synthesis, the AGENTS.md header (`**Type :** {{PROJECT_TYPE}}`) and the analysis card (`--brief`).
- `New-HermesProject.ps1`: new `-Type UQAC|Privé` parameter.
- `profiles/default/SOUL.md`: always ask the type.
- The type changes nothing else yet (same folder root, same steps).

## Capabilities

### New Capabilities

### Modified Capabilities

- `project-kickoff`: project type asked and recorded.

## Impact

- Existing projects have no type line; nothing is changed in them.
