## MODIFIED Requirements

### Requirement: Tabs
The project page SHALL show five tabs in this order: « Project information », Chats, Kanban, Questions, Knowledge Search. « Project information » SHALL hold the instructions, memory, knowledge, folders and links. The chat composer SHALL appear only on the Chats and Knowledge Search tabs.

#### Scenario: Kanban tab open
- **WHEN** the user opens the Kanban tab
- **THEN** only the board is shown, filling the page, with no instructions, memory or folders panels

## ADDED Requirements

### Requirement: Questions tab lists question files
The Questions tab SHALL list the Markdown files of the project folder whose name matches `*Questions*V<n>.md`, keeping only the latest version of each, and SHALL show each question (`**Qn. …**`) with its numbered choices, the choice marked « (recommandé) » highlighted, and an « Autre » field. Questions marked « (MS) » SHALL accept several choices.

#### Scenario: DO questions file
- **WHEN** the project folder holds `1Do/revue/1234567DoQuestionsCollecteV0.3.md` and `…V0.4.md`
- **THEN** the tab shows the 26 questions of V0.4 only, each with its choices as buttons

### Requirement: Answers saved where agents read them
Saving an answer SHALL write one row (number, field, question, answer, date, questions file) in `0Commun/correspondance/<yyyymmdd>ReponsesCollecteDo.md` (`…Da.md` for a file under `2Da/`) of the nearest ancestor folder holding `0Commun/`, or else in `<questions file name without version>Reponses.md` beside the questions file. A second answer the same day SHALL replace that row. The tab SHALL show the most recent saved answer of each question.

#### Scenario: Answer clicked
- **WHEN** the user picks choice 1 of Q24 and saves
- **THEN** today's `ReponsesCollecteDo.md` has a Q24 row with that choice, and the tab shows Q24 as answered

### Requirement: Answer route checks its input
The answer route SHALL accept only a questions file inside the project folder whose name matches the pattern, an existing question number, and choice numbers of that question; free text SHALL be at most 2000 characters, kept on one line, with table separators escaped.

#### Scenario: Path outside the project
- **WHEN** a request names `..\..\x\QuestionsV1.md`
- **THEN** the route refuses it and writes nothing
