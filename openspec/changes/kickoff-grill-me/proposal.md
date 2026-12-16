## Why

The owner wants the agent to question them about a new project before creating it, with the `grill-me` skill, so the project, its AGENTS.md and the background analysis start from the user's real goal, scope and constraints instead of the default goal « Comprendre le sujet et décider de la suite ». Today the kickoff explicitly asks no questions, and the main agent may ask only one question.

## What Changes

- `skills/project-kickoff/SKILL.md`: new step A0 « Cadrage »: before creating anything, the chat agent loads `grill-me` and interviews the user, bounded for the local model (at most 3 rounds of at most 5 numbered questions, each with a recommendation, in French, no tool calls). « vas-y » adopts the remaining recommendations; « sans questions » or « juste crée le projet » skips the step. The synthesis (goal, scope in/out, constraints, expected deliverable) becomes the project's « Cadrage ».
- `templates/AGENTS.md`: new « Cadrage » section (`{{CADRAGE}}`).
- `scripts/delegate_analysis.py`: optional `--brief` argument, added to the analysis card body.
- Part B step 1 (Frame): the worker reads the Cadrage (AGENTS.md or card body) and derives its key questions from it.
- `profiles/default/SOUL.md`: the « one question » rule has an exception for the kickoff Cadrage.
- **BREAKING (behaviour)**: a short request such as « crée un projet sur X » no longer creates the project in the same turn; it first gets a round of questions.
- Fix: the skill's front matter closing `---` was glued to the `related_skills` line.

## Capabilities

### New Capabilities

### Modified Capabilities

- `project-kickoff`: interview with grill-me before creating the project; Cadrage recorded in AGENTS.md and sent to the analysis card.
- `main-agent`: may ask the kickoff Cadrage rounds instead of a single question.
- `project-analysis`: framing starts from the Cadrage.

## Impact

- `grill-me` is already installed for the default profile (`skills/hub-skills.txt`, `official/software-development/grill-me`); no installer change.
- Kickoff takes one to four more chat turns.
- Existing projects are untouched (no Cadrage section; the worker falls back to subject and goal).
