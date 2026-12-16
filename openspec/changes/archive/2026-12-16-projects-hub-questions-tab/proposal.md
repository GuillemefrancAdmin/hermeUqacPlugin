## Why

Agents write questions for the owner as Markdown files with numbered answer choices (for example the DO specialist's `<code>DoQuestionsCollecteV0.x.md`). Answering them today means editing files by hand. The owner wants a page in Hermes where they click the answers.

## What Changes

- Projects Hub project page: a fifth tab « Questions », after Kanban. It lists the question files found in the project folder (`*Questions*V<n>.md`, latest version of each), shows each question with its choices as buttons (several for questions marked « (MS) »), the recommended choice marked, and an « Autre » field, and saves each answer.
- Routes in `dashboard/plugin_api.py`: `GET /workspace/{id}/questions` (files, parsed questions, saved answers) and `POST /workspace/{id}/questions/answer` (one answer).
- Answers are written where the agents read them: in a DO/DA project (an ancestor folder holding `0Commun/`), `0Commun/correspondance/<yyyymmdd>ReponsesCollecteDo.md` (`…Da.md` under `2Da/`); elsewhere `<questions file name without version>Reponses.md` beside the questions file. One table row per question (number, field, question, answer, date, questions file); a newer answer replaces the row of the same day, and the most recent file wins when reading.
- Only the owner's own Hermes app: no route outside the existing plugin API, nothing exposed to other machines.

## Capabilities

### New Capabilities

### Modified Capabilities

- `projects-hub-workspace`: Questions tab (the « Tabs » requirement now lists five tabs).

## Impact

- Gateway restart needed for the new routes (only when no card is running).
- The DO skill already reads `0Commun/correspondance/*ReponsesCollecteDo.md` before writing, so answers given in the tab are used at the agent's next run.
