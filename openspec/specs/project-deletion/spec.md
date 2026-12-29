# project-deletion Specification

## Purpose
The backend of deleting a UQAC project from this Hermes: the plan that says what would be removed, the confirmed deletion of the boards, entries, chats and folder, the protections that keep drives, home folders and the Hermes folder, and the adding back of a project that Hermes lost. The page's confirmation dialog is specified in `projects-page`.

## Requirements

### Requirement: Delete plan changes nothing
`GET /workspace/{id}/delete-plan` SHALL return the project's name, folder, file count, whether the folder may be deleted, its existing kanban boards, the agent entries that point at it, and the chats about it, and SHALL change nothing.

#### Scenario: Plan for a project with two phases started
- **WHEN** the page requests the delete plan of a UQAC project whose phase 1 and 2 boards exist
- **THEN** the response lists those two boards, each agent entry and each chat with its title and message count, and no board, entry, chat or file is changed

#### Scenario: Project not found
- **WHEN** the page requests the delete plan of an unknown project id
- **THEN** the response is 404 with « Project not found »

### Requirement: Deletion needs the project name
`POST /workspace/{id}/delete` SHALL delete only when the body's `confirm` equals the project's name after trimming spaces; otherwise it SHALL answer 400 with the code `not_confirmed` and delete nothing.

#### Scenario: Wrong name
- **WHEN** the body's `confirm` is « Test » for a project named « Test DO »
- **THEN** the response is 400 with `not_confirmed` and nothing is removed

### Requirement: Everything about the project removed in this Hermes
A confirmed deletion SHALL remove, in this order, every kanban board of the project's phases, the chats about this project only, the project's entry in each agent's projects, and then the folder. Each step SHALL report one line, starting with ✓ when done and ✗ when not.

#### Scenario: Confirmed deletion
- **WHEN** the body's `confirm` matches « Test DO » and the project has boards, chats and entries
- **THEN** the boards are deleted, the chats and entries are removed, the folder is deleted, and the response is `{"ok": true, "report": [...]}` with one ✓ line per item

#### Scenario: One step fails
- **WHEN** one board cannot be deleted
- **THEN** its line starts with ✗, the other steps still run, and the response has `"ok": false`

### Requirement: Chats shared with another project kept
A chat SHALL be deleted only when it names this project's folder and names no other UQAC project's folder; a chat that also names another UQAC project SHALL be kept, and so SHALL a chat that may name one. Paths SHALL be compared without regard to capitals, accented ones included, to the kind of slash, or to the JSON escapes of tool calls.

#### Scenario: Accented capital in the path
- **WHEN** a chat names the folder of « Évaluation VMware », as text or inside a tool call
- **THEN** the delete plan lists that chat

#### Scenario: Chat naming two projects
- **WHEN** a chat mentions the folders of « Test DO » and « Ventoux »
- **THEN** the chat is not deleted

#### Scenario: Chat naming a longer folder
- **WHEN** a chat mentions « C:\UQAC\Alpha 2 » and the project folder is « C:\UQAC\Alpha »
- **THEN** that chat is not treated as naming « Alpha »

### Requirement: Protected folders never deleted
The folder SHALL be deleted only when it is a UQAC project folder, has at least three path parts, and is neither a drive root, the user's home folder nor the Hermes folder; otherwise the report SHALL say the folder is kept (« ✗ Dossier … gardé »).

#### Scenario: Project at a drive root
- **WHEN** a UQAC project folder is `C:\` itself
- **THEN** the folder is kept and the report says so

#### Scenario: Home folder
- **WHEN** the project's folder is the user's home folder
- **THEN** the folder is kept and nothing in it is removed

### Requirement: Memory Wiki and SourceBook untouched
Deleting a project SHALL NOT delete or change any SourceBook notebook or the Memory Wiki, and the deletion code SHALL have no step that removes them.

#### Scenario: Deleted project with a SourceBook
- **WHEN** a confirmed deletion runs on a project that has a SourceBook notebook
- **THEN** the notebook and the Memory Wiki remain as they were

### Requirement: Lost project added back
When `GET /projects` runs, the plugin SHALL add back to the uqac agent's projects each UQAC project that has a folder with `AGENTS.md` (« Type : UQAC »), a card on a kanban board naming it (« Projet : »), and no entry in any agent; the check SHALL run at most every 30 seconds, and each project added back SHALL be logged as a warning.

#### Scenario: Entry lost by Hermes
- **GIVEN** the folder and boards of « Ventoux » exist but no agent lists it
- **WHEN** the page requests `GET /projects` more than 30 seconds after the last check
- **THEN** « Ventoux » is added to the uqac agent's projects and a warning is logged

#### Scenario: Page opened from another agent
- **GIVEN** Hermes 1.1, which keeps one project list for all the agents and shows each agent only its own projects
- **WHEN** the page runs in the default agent and « Ventoux » belongs to the uqac agent
- **THEN** « Ventoux » is listed once, no copy is added, no warning is given, and « Supprimer » removes its entry

#### Scenario: Check too soon
- **WHEN** `GET /projects` runs less than 30 seconds after the last check
- **THEN** no project is added back

### Requirement: Deleted project never comes back
A project deleted with this endpoint SHALL NOT be added back, because its boards are removed with it.

#### Scenario: Page refreshed after deletion
- **WHEN** the page reloads after « Test DO » was deleted
- **THEN** « Test DO » is not listed and is not added back
