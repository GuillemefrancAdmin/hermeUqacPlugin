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

### Requirement: Work done in the chat is tracked
When a task is done in the chat, the agent SHALL comment « En cours dans le chat » on its card when starting and complete it with a result naming what was produced and where. A stuck task SHALL get a comment with the question and stay blocked. Agents SHALL check the board for an existing card (or use an idempotency key) before creating one.

#### Scenario: Task finished in chat
- **WHEN** the agent finishes writing a document requested in the chat
- **THEN** the matching card is completed with the file path in its result

### Requirement: French and camelCase
Card titles, bodies, comments and results SHALL be in French. Files and folders created in a project SHALL be named in camelCase, except names tools look for (AGENTS.md, ANALYSIS.md, DECISIONS.md, README.md, framework files).

#### Scenario: New document
- **WHEN** an agent creates a supplier comparison file
- **THEN** it is named like `comparatifFournisseurs.xlsx`
