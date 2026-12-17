# uqac-project-management Specification

## Purpose
Defines the Cadrage (grill interview) management for UQAC projects: the uqac-project-management plugin stores and reports Cadrage state  14 questions with lettered choices (A 13D), saved answers, and a clarity report over the fixed points  14 under the kickoff grill rules (rounds of at most 5 numbered French questions, 2 to 4 lettered choices each, one recommended letter). The clarity judgement (vague answers, contradictions) stays with the agent; the plugin stores and reports state, it does not decide clarity. Any coding agent in this repository must keep the plugin's routes and input checks aligned with this spec.

## Requirements

### Requirement: Plugin folder and link
The plugin SHALL live in `plugins/uqac-project-management/` of this repository (API-only: `plugin.yaml`, `dashboard/manifest.json`, `dashboard/plugin_api.py`, `README.md`), and Hermes SHALL reach it through a folder link from its home (`%LOCALAPPDATA%\hermes\plugins\uqac-project-management`). Hermes's automatic plugin update SHALL NOT change it: it runs from this repository, and new versions are merged only with `git subtree pull` when an author repository exists.

#### Scenario: Editing the plugin API
- **WHEN** someone changes `dashboard/plugin_api.py` in this repository
- **THEN** the running Hermes uses the change after a gateway restart, with no copy step

### Requirement: UQAC projects list
The `GET /projects` route SHALL list only the projects whose `AGENTS.md` header carries « Type : UQAC », each with a Cadrage summary: the latest Cadrage questions file, the question count, and the answered/open counts. Projects of another type SHALL NOT be listed.

#### Scenario: Mixed project list
- **WHEN** the projects root holds a UQAC project and a personal project
- **THEN** `GET /projects` returns only the UQAC project, with its Cadrage summary

### Requirement: Cadrage state from the latest questions file
The `GET /workspace/{id}/cadrage` route SHALL read the latest version of each `*CadrageQuestions*V<n>.md` file of the project folder, parse every question (`**Qn. …**`) with its lettered choices (A to D) and the recommended letter, read the saved answers, and report per fixed point whether it is clear (every question of the point answered) or open. The clarity judgement itself (vague answers, contradictions) stays with the agent; the route reports state, not judgement.

#### Scenario: Latest version wins
- **WHEN** the folder holds `cadrageQuestionsV0.3.md` and `cadrageQuestionsV0.4.md`
- **THEN** the route shows the questions of V0.4 only, with answers read from the answers file

### Requirement: Answers saved where agents read them
Saving an answer SHALL write one row (number, point, question, answer, date, questions file) in `0Commun/correspondance/<yyyymmdd>ReponsesCadrage.md` of the nearest ancestor folder holding `0Commun/`, or else in `<base>Reponses.md` beside the questions file. A second answer the same day SHALL replace that row. The route SHALL show the most recent saved answer of each question.

#### Scenario: Answer saved
- **WHEN** the user picks letter B of Q3 and saves
- **THEN** today's answers file has a Q3 row with that letter, and the route shows Q3 as answered

### Requirement: Answer route checks its input
The answer route SHALL accept only a questions file inside the project folder whose name matches the pattern, an existing question number, and a letter among that question's choices; free text SHALL be at most 2000 characters, kept on one line, with table separators escaped. A path outside the project SHALL be refused.

#### Scenario: Path outside the project
- **WHEN** a request names `..\..\x\CadrageQuestionsV1.md`
- **THEN** the route refuses it and writes nothing

### Requirement: Round route enforces the grill rules
The `POST /workspace/{id}/cadrage/round` route SHALL accept at most 5 questions per round, each with 2 to 4 lettered choices (A to D) and exactly one recommended letter among them, and SHALL write the round into the project's next version questions file (`V<n>` incremented), so the agents read the latest round. A round that breaks a limit SHALL be refused.

#### Scenario: Round over the limit
- **WHEN** a round sends 6 questions
- **THEN** the route refuses it and writes nothing

### Requirement: Questions written in French with lettered choices
Questions and answers stored by the plugin SHALL be in French, with lettered choices (A to D) on their own lines and the recommended letter marked, matching the kickoff Cadrage format.

#### Scenario: Round recorded
- **WHEN** a valid round is recorded
- **THEN** the new questions file shows each question with lettered choices and one recommended letter
