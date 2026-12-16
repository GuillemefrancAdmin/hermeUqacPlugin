# project-tasks Specification

## Purpose
Every task of a project is a card on that project's own Kanban board, in « tracker » mode: agents record work, and the user decides what runs in the background. Implemented by the « Tasks on the project board » section of `skills/project-kickoff/SKILL.md` and the AGENTS.md template.

## Requirements

### Requirement: Cards on the project's board
Agents SHALL create and update a project's cards on the board whose slug is the project slug, passing the board and project on every Kanban call.

#### Scenario: Card for a project task
- **WHEN** an agent records a task for project `lims`
- **THEN** the card is on board `lims`, not on the active or default board

### Requirement: Planned tasks wait for the user
A planned task (next step, idea, note) SHALL be created with status blocked and a body ending with « En attente du feu vert : débloque la tâche pour la lancer en arrière-plan, ou demande-la dans le chat. ». The only card created ready without asking is the kickoff's « Analyse approfondie » card.

#### Scenario: Next step noted
- **WHEN** the user asks to note a next step
- **THEN** a blocked card is created and no background worker picks it up

#### Scenario: User starts a card
- **WHEN** the user moves a card to « Prête » (ready) or says « lance-la »
- **THEN** a background worker picks it up and the card shows running, then done or review

### Requirement: Every card has an assignee
Every card SHALL have an assignee: `researcher` for research, sources, analysis, comparisons and briefings; `default` for everything else.

#### Scenario: Comparison task
- **WHEN** a card asks for a comparison of solutions
- **THEN** its assignee is `researcher`

### Requirement: French and camelCase
Card titles, bodies, comments and results SHALL be in French. Files and folders created in a project SHALL be named in camelCase, except names tools look for (AGENTS.md, ANALYSIS.md, DECISIONS.md, README.md, framework files).

#### Scenario: New document
- **WHEN** an agent creates a supplier comparison file
- **THEN** it is named like `comparatifFournisseurs.xlsx`

### Requirement: Work asked for in the chat runs in the background
When the user asks in the chat for a project task to be done now, the chat agent SHALL unblock its card, or create it ready with an assignee, so a background worker runs it; it SHALL NOT do the task in the chat. The worker SHALL complete the card with a result naming what was produced and where. A stuck task SHALL get a comment with the question and stay blocked. Agents SHALL check the board for an existing card (or use an idempotency key) before creating one.

#### Scenario: Task asked for in chat
- **WHEN** the user asks in the chat to write a document for the project now
- **THEN** its card is ready with an assignee, a worker writes the document, and the card is completed with the file path in its result

### Requirement: Questions on cards carry answer choices
A question to the user written on a card (comment or result), by any agent working in a project, SHALL list 2 to 4 numbered answer choices, the recommended one first, ending with « Autre : précisez ». The project's `AGENTS.md` template SHALL say so.

#### Scenario: Agent blocked on a project card
- **WHEN** an agent working on a project card needs a decision from the user
- **THEN** it comments the question with numbered choices and blocks the card
