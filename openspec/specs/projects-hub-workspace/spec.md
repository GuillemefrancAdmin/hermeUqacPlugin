# projects-hub-workspace Specification

## Purpose
The project page of the Projects Hub plugin, customised so a project's Kanban board is usable in place: status columns, card details, and the same card actions as Hermes's own Kanban page. Implemented in `plugins/projects-hub` (desktop/plugin.js for the page, dashboard/plugin_api.py for the routes).

## Requirements

### Requirement: Tabs
The project page SHALL show four tabs in this order: « Project information », Chats, Kanban, Knowledge Search. « Project information » SHALL hold the instructions, memory, knowledge, folders and links. The chat composer SHALL appear only on the Chats and Knowledge Search tabs.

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
