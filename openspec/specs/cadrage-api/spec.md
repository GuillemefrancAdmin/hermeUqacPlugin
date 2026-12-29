# cadrage-api Specification

## Purpose
A dashboard API, mounted by Hermes at `/api/plugins/uqac-project-management`, stores and reports the Cadrage state of UQAC projects: question rounds, lettered-choice answers and a clarity report over the fixed points. Judging clarity (vague answers, contradictions) stays with the agent.

## Requirements

### Requirement: UQAC projects
`GET /projects` SHALL list the projects whose `AGENTS.md` header carries « Type : UQAC ». Each project SHALL come with a Cadrage summary that counts the questions and the answers.

#### Scenario: Project not flagged UQAC
- **WHEN** a project's `AGENTS.md` lacks « Type : UQAC »
- **THEN** it is not listed

### Requirement: Cadrage state
`GET /workspace/{id}/cadrage` SHALL return the latest version of the project's questions file (`*CadrageQuestions*V<n>.md`). The response SHALL include:
- the questions, with the section (fixed point) of each. The file may hold rounds in two formats, and both SHALL be read:
  - `grill-me` rounds (the `uqac` agent's skill): `❓ Qn — question`, then `➡️ Recommandation : …` as free text, returned as `recommendation`, with no choices;
  - earlier rounds: `**Qn. …**` with lettered choices A–D and `➡️ Recommandation : B`, returned as `choices` and `recommended`;
- the latest saved answer for each question;
- a clarity report.

In the clarity report, a fixed point is « clair » when every question of its section has an answer, and « ouvert » otherwise.

#### Scenario: grill-me round
- **WHEN** the latest questions file holds `❓ Q1 — Échéance : pour quand ?` followed by `➡️ Recommandation : automne 2027.`
- **THEN** Q1 is returned with no choices, `recommended` null and `recommendation` "automne 2027."
- **AND** an answer to Q1 is saved from free text (`other`)

#### Scenario: Unknown project
- **WHEN** the project id does not exist
- **THEN** the route answers 404 `not_found`

### Requirement: Saving an answer
`POST /workspace/{id}/cadrage/answer` SHALL take `path`, `qid`, `letter` and `other`, and save one answer row. It SHALL write a dated file under `0Commun/correspondance/` (named `<date>ReponsesCadrage.md`) when an ancestor folder of the questions file has `0Commun`. Otherwise it SHALL write a dated `<base>Reponses.md` next to the questions file. A new answer to the same question SHALL replace the earlier row. The write SHALL be atomic.

#### Scenario: Invalid answer
- **WHEN** the path is not a questions file of the project, the question is unknown, the letter is not offered, the "Autre" text exceeds 2000 characters, or both letter and text are empty
- **THEN** the route answers 400 with the matching code: `bad_path`, `bad_question`, `bad_choice`, `too_long` or `empty`

### Requirement: Grill rules for a round
`POST /workspace/{id}/cadrage/round` SHALL accept at most 5 questions. Each question SHALL have:
- text;
- 2 to 4 choices with distinct letters A–D and labels;
- a recommended letter among its choices.

The round SHALL be written to the project's next-version questions file (`cadrageQuestionsV0.1.md` when none exists; then `V0.2`, `V0.3`… beside the latest one), with its section as a « ## » heading and « ➡️ Recommandation : X » under each question. The question numbers SHALL go on from the latest file, so that no question gets the answer of an earlier round.

#### Scenario: Second round
- **WHEN** a round is recorded after `cadrageQuestionsV0.1.md`, which ends at Q5
- **THEN** it is written to `cadrageQuestionsV0.2.md` and starts at Q6

#### Scenario: Too many questions
- **WHEN** a round has 6 questions
- **THEN** the route answers 400 `too_many`

#### Scenario: Recommended letter not offered
- **WHEN** the recommended letter is not among the question's choices
- **THEN** the route answers 400 `bad_rec`
