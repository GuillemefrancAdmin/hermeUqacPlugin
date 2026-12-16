# projects-hub-workspace Specification

## Purpose
The project page of the Projects Hub plugin, customised so a project's Kanban board is usable in place: status columns, card details, and the same card actions as Hermes's own Kanban page. Implemented in `plugins/projects-hub` (desktop/plugin.js for the page, dashboard/plugin_api.py for the routes).

## Requirements

### Requirement: Tabs
The project page SHALL show five tabs in this order: « Project information », Chats, Kanban, Questions, Knowledge Search. « Project information » SHALL hold the instructions, memory, knowledge, folders and links. The chat composer SHALL appear only on the Chats and Knowledge Search tabs.

#### Scenario: Kanban tab open
- **WHEN** the user opens the Kanban tab
- **THEN** only the board is shown, filling the page, with no instructions, memory or folders panels

### Requirement: Cards from the project's own board
The page SHALL show every non-archived card of the project's bound board, plus cards on the active board that belong to the project (project id or slug, tenant, or a workspace inside the project folder), up to 500 cards. Archived cards SHALL NOT be shown.

#### Scenario: Card on the project board
- **WHEN** project `lims` is bound to board `lims` and a card exists there with no project field
- **THEN** the card appears on the LIMS project page

### Requirement: Status columns
Cards SHALL be shown in status columns: À faire, Planifiée, Prête, En cours, Bloquée, À revoir, Terminée (plus triage when used). Prête, En cours, Bloquée and Terminée SHALL always be visible, even when empty.

#### Scenario: No running card
- **WHEN** no card is running
- **THEN** the « En cours » column is still shown, empty

### Requirement: Card details on left click
A left click on a card SHALL open a details window with title, status, assignee, id, creation date, description, result, comments and runs, and a button to open the Kanban page.

#### Scenario: Gateway offline
- **WHEN** the details route cannot be reached
- **THEN** the window says the details are unavailable and to restart the gateway

### Requirement: Right-click actions like the Kanban page
A right click on a card SHALL offer Ouvrir, « Déplacer vers <statut> » for every status except the current one and the locked ones (En cours, À revoir, Planifiée), Archivée, and Supprimer (after confirmation). Moves and deletes SHALL go through Hermes's own Kanban plugin functions, on the card's own board, and the board SHALL refresh afterwards.

#### Scenario: Unblock a card
- **WHEN** the user right-clicks a blocked card and chooses « Déplacer vers Prête »
- **THEN** the card becomes ready on its project board and a background worker can pick it up

### Requirement: Updates under my control
Hermes's automatic plugin update SHALL NOT change this plugin: it runs from this repository through a folder link, and new author versions are merged only with `git subtree pull`.

#### Scenario: Hermes plugin auto-update
- **WHEN** Hermes runs its daily plugin update
- **THEN** Projects Hub is skipped because it is a linked folder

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
