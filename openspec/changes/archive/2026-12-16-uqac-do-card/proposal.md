## Why

For UQAC projects, the owner wants the opportunity file (dossier d'opportunité, DO) written after the analysis, with the DO specialist agent. The card must wait for the owner's go-ahead.

## What Changes

- `skills/project-kickoff/SKILL.md` part B step 6: for a UQAC project, the analysis worker also creates the planned (blocked) card « Rédiger le dossier d'opportunité (DO) », assignee `default`, workspace = the project folder, before completing its own card. The card body tells the worker to use the DO specialist agent built by the `agentSpecialisteDo` project, and to comment and stay blocked if that agent is not available yet.
- Personal projects get no DO card.

## Capabilities

### New Capabilities

### Modified Capabilities

- `project-analysis`: DO card for UQAC projects.

## Impact

- The DO specialist agent does not exist yet (card « Construire l'agent spécialiste DO » of the `agent-specialiste-do` board). Until it does, an unblocked DO card only comments and blocks again. When it exists, the card body should name it exactly (skill or profile, and assignee).
