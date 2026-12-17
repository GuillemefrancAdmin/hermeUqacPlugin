## Why

The owner runs UQAC projects (Université du Québec à Chicoutimi) whose Cadrage must follow the grill
rules: rounds of at most 5 numbered French questions, each with 2 to 4 lettered choices (A–D) and one
recommended letter, asking until the fixed points (type, goal, in scope, out of scope, audience,
constraints, deadline, deliverable, sources) are all clear. Nothing today records those rounds and
answers as files the agents can read, so the Cadrage state is lost between turns and the next round
cannot be prepared from what is already answered.

## What Changes

- New plugin `plugins/uqac-project-management` (API-only; no desktop page yet): routes mounted at
  `/api/plugins/uqac-project-management/`:
  - `GET /projects` — projects flagged « Type : UQAC », each with its Cadrage summary (latest
    questions file, question count, answered/open counts).
  - `GET /workspace/{id}/cadrage` — the project's Cadrage state: latest Cadrage questions file
    (`*CadrageQuestions*V<n>.md`, latest version), each question with its lettered choices and the
    recommended letter, the saved answers, and a clarity report over the fixed points.
  - `POST /workspace/{id}/cadrage/answer` — save one answer (checks: file inside the project folder,
    existing question, letter among that question's choices; free text ≤ 2000 characters, one line,
    table separators escaped), written where the agents read it.
  - `POST /workspace/{id}/cadrage/round` — record a grill round (checks: ≤ 5 questions, 2–4 lettered
    choices each, one recommended letter per question) into the project's versioned questions file.
- Answers written in `0Commun/correspondance/<yyyymmdd>ReponsesCadrage.md` when the project folder
  (or an ancestor) holds `0Commun/`, else in `<base>Reponses.md` beside the questions file; a
  second answer the same day replaces that row.
- `repository-layout` spec Reference updated in the same change with the new plugin folder and its
  link from the Hermes home.

## Capabilities

### New Capabilities

- `uqac-project-management`: Cadrage management for UQAC projects under the grill rules.

### Modified Capabilities

(none — the `repository-layout` Reference is updated directly, no requirement delta)

## Impact

- Gateway restart needed for the routes (only when no Kanban card is running).
- No desktop page yet: the routes are reachable over HTTP only; a page can follow in a later change.
- The clarity judgement (vague answers, contradictions) stays with the agent per the kickoff skill;
  the plugin stores and reports the state, it does not decide clarity itself.
- Existing projects keep their files; the plugin reads and writes only in UQAC-flagged projects.