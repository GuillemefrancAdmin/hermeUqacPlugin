# resume-and-restart Specification

## Purpose
A UQAC project can be stopped at any time and resumed later in another chat, from the board, the resume note in `AGENTS.md` and the files of each phase. A phase can also be restarted from zero, with its earlier work archived. This spec covers the `/uqac resume` and `/uqac recommencer` commands and the `uqac_project` actions `list_projects`, `resume`, `save_state` and `restart_phase`.

## Requirements

### Requirement: Resume command
`/uqac resume [<dossier>]` SHALL be accepted, with the aliases `reprendre` and `continue`. In a chat with an installed bundled agent, with no folder, it SHALL ask the agent to list the projects and ask which one to resume. With a folder that is a UQAC project, it SHALL ask the agent to resume that project directly.

#### Scenario: Folder given
- **WHEN** the user types `/uqac resume D:\Projets\lims` in an uqac chat and the folder has `Type : UQAC`
- **THEN** the reply says « Reprendre « lims » : l'agent relit où vous en étiez et continue. »

#### Scenario: Folder is not a project
- **WHEN** the folder given has no `AGENTS.md` with « Type : UQAC »
- **THEN** the command answers that it is not a UQAC project folder and changes nothing

### Requirement: Resume outside an uqac chat
Outside an uqac agent chat, `/uqac resume` SHALL NOT start a resume. It SHALL tell the user to type it in a chat with the uqac agent (Agents → uqac).

#### Scenario: Default agent
- **WHEN** the user types `/uqac resume` in the default agent
- **THEN** the reply asks for a chat with the uqac agent and nothing is injected

### Requirement: List of projects
`list_projects` SHALL list the UQAC projects known to the Hermes agents, most recently changed first, each with its name, its current phase, the step of its resume note (or « pas de note de reprise »), its last change and its folder. Each folder SHALL appear once. With no project, it SHALL say so and suggest `/uqac newProject`.

#### Scenario: Two projects
- **WHEN** two UQAC projects exist and one was changed more recently
- **THEN** the list numbers the recent one first, each with its folder on a second line

### Requirement: Resume state
The `resume` action SHALL return, for a project: its current phase, the SourceBook notebook, the resume note, the phase's board with each card's status and skill step, the current step with its last comments, the question files of the phase, the reference documents (those added after the review marked), and the latest Word deliverable with its number of Word comments.

#### Scenario: Current step waiting
- **WHEN** `resume` is called and the current step is blocked
- **THEN** the state marks it « en attente de l'usager (card_start pour la reprendre) »

### Requirement: Requests of the page done first
`resume` SHALL list the requests made in the UQAC Projets page that are not done (values, corrections, approval), with the document and version each is about, and say when that document changed since. The agent SHALL do them before anything else, then close each with the action `page_request_done` and a short summary. It SHALL NOT apply an approval whose document changed: it asks the user again.

#### Scenario: Values sent from the page
- **GIVEN** the user sent two values for the dossier d'affaires V2 from the page
- **WHEN** the agent resumes the project
- **THEN** it writes the V3 with these values, calls `page_request_done`, and the request leaves the page's list

### Requirement: Steps without spoken summary
`resume` SHALL list the done steps, of this phase and the earlier ones, that lack their written or their spoken summary, so that the agent makes them with `step_summary` and `phase`. For a step already done, `step_summary` SHALL write both and ask for no answer.

#### Scenario: Done step without audio
- **WHEN** a step is done and has no `audio/<NN>-<key>` file
- **THEN** the resume state lists it under « Étapes terminées sans résumé écrit ou audio »

### Requirement: Resume note
`save_state` SHALL require `step` and `next`, else it SHALL refuse and write nothing. It SHALL write the « ## Reprise » section of `AGENTS.md`, replacing any previous one, with the step, summary, pending questions (or « aucune ») and next action, and SHALL add the same text as a comment on the current card. Headings and labels inside these texts SHALL be neutralized, so that the note is read back whole and replaced whole. The page SHALL NOT show « aucune » as a question that waits.

#### Scenario: Pause requested
- **WHEN** `save_state` is called with `pause` true
- **THEN** the note is written and the current card is put on wait with « Pause — <étape> »

### Requirement: No question asked again
When a project is resumed, the agent SHALL continue from the current step and SHALL NOT ask again a question that has an answer in the question files. It SHALL ask only what the user wants to change.

#### Scenario: Resume after a round
- **WHEN** a project resumes at a step whose round 2 answers are in the question file
- **THEN** the agent asks only the questions still open, and not the answered ones

### Requirement: Restart command
`/uqac recommencer <phase> <dossier>` SHALL be accepted, with the alias `restartPhase` and `restart-phase`. The phase SHALL be a number. Without a folder, the agent SHALL ask which project, from the list. Outside an uqac chat it SHALL say so and inject nothing.

#### Scenario: Missing phase
- **WHEN** the user types `/uqac recommencer` with no number
- **THEN** the reply shows the usage « Tapez /uqac recommencer <phase> <dossier> »

### Requirement: Restart archives the phase's work
`restart_phase` SHALL refuse a phase out of range or later than the project's current phase. For that phase and each later one, it SHALL move the files and folders of the phase folder, except `userfileinput/` and `_archive/`, into `<phase folder>/_archive/<yyyymmdd-hhmm>/`, and SHALL keep `userreference/`. An archive folder that already exists SHALL NOT be used again: the next is `<yyyymmdd-hhmm>-2`.

#### Scenario: Restarted twice in the same minute
- **WHEN** `restart_phase` is called twice within a minute
- **THEN** each set of files has its own archive folder and none is overwritten

#### Scenario: Phase 2 restarted
- **WHEN** `restart_phase` is called for phase 2 of a project in phase 3
- **THEN** phase 2 and phase 3 files move to their `_archive/<stamp>/` folders, and phase 1 is untouched

### Requirement: Restart keeps the documents and SourceBook
A restart SHALL keep the user's documents in `userfileinput/` and the SourceBook notebooks.

#### Scenario: Documents kept
- **WHEN** a phase with `userfileinput/` is restarted
- **THEN** its documents are still in `userfileinput/`

### Requirement: Restart resets the boards
A restart SHALL archive every card of the boards from that phase on, then create a fresh board for that phase, and SHALL remove the « ## Reprise » section of `AGENTS.md`. For phase 1, its card `initialisation` SHALL be done (the project's name, folder and reference documents are kept). A note on the new board's first card SHALL say the phase was restarted.

#### Scenario: Restart phase 2
- **WHEN** phase 2 is restarted
- **THEN** the board of phase 2 is fresh, phase 3's board is emptied, and the resume note is gone

### Requirement: Restart then resume
After a restart from `/uqac recommencer`, the agent SHALL receive the report and SHALL resume the project at the first step of the phase, following the phase's skill.

#### Scenario: Restart from the command
- **WHEN** `/uqac recommencer 2 <dossier>` succeeds
- **THEN** the reply shows the archive report, and the agent starts phase 2 at its first step
