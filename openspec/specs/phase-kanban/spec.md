# phase-kanban Specification

## Purpose
Each LGGRI phase of a UQAC project is a kanban board whose cards are the steps of `agents/phases.yaml`, chained in that order, so that exactly one step is the current one. The agent moves the board with the `uqac_project` card actions, and the plugin's `uqac_kanban.py` keeps it in order, adding missing steps when a project is resumed.

## Requirements

### Requirement: Steps come from agents/phases.yaml
The step list of each phase SHALL be read from `agents/phases.yaml`, in the order written there. Each card SHALL carry its `key`, `title`, `who` (`usager` or `agent`) and optional `step` (the skill step it follows). Editing the file SHALL change the cards of boards created afterwards, and of existing boards at their next resume.

#### Scenario: Phase 2 board
- **WHEN** phase 2 · Dossier d'opportunité starts
- **THEN** its board holds the seven cards of `2-dossier-opportunite` in the order of `agents/phases.yaml`, the first being `sourcebook`

### Requirement: Cards form a chain
Each card SHALL have the card before it as its parent, the first card having none. Finishing a card SHALL make the next one ready. A card SHALL NOT be finished while an earlier card is still open.

#### Scenario: Finishing out of order
- **WHEN** `card_done` is called for `redaction` of phase 2 while `faisabilite` is not done
- **THEN** nothing is finished and the reply says that the steps are done in order and names `faisabilite`

### Requirement: One current step
The board SHALL have at most one current step: the first card not done. It SHALL be `ready`, or `blocked` when it waits for the user (kind `needs_input`). Every later open card SHALL be `todo`. A card SHALL have `completed_at` when it is done.

#### Scenario: Current step waiting
- **WHEN** the current step is put on wait with `card_wait`
- **THEN** that card is blocked as waiting for the user, the later cards stay `todo`, and `resume` reports it as « en attente de l'usager »

### Requirement: Done, wait and start
`card_done` SHALL mark the card done with its summary as result and report the next current step, or « Every step of the phase is done ». `card_wait` SHALL block a card that is not done, with the reason. `card_start` SHALL unblock a blocked card and SHALL refuse a done card. Both SHALL refuse a step that comes after the current one, name the current step and change nothing.

#### Scenario: A later step started
- **WHEN** `card_start` or `card_wait` is called for a step after the current one
- **THEN** the reply starts with ✗ and names the current step, and the board does not change

#### Scenario: Last step done
- **WHEN** the last card of a phase is finished with `card_done`
- **THEN** the reply says « Every step of the phase is done. »

### Requirement: Notes on a card
`card_note` SHALL add a comment to the named card. The last three comments of the current card SHALL be shown in `resume`.

#### Scenario: Note on the current step
- **WHEN** `card_note` is called with a comment for the current card
- **THEN** the comment is added to that card and appears under « Étape courante » in the resume

### Requirement: Reopening an earlier step
`card_reopen` SHALL make a done card the current step, add a comment « Reprise à cette étape », and send every later card that is done, ready or blocked back to `todo`. It SHALL refuse a later card that is not started.

#### Scenario: Reopen after a done step
- **WHEN** `card_reopen` is called for the done card `comparer` of phase 3 while `choisir` is ready
- **THEN** `comparer` is ready again and `choisir` goes back to `todo`

### Requirement: Adding a step
`card_add` SHALL add a step at the end of the board, with the given key and title. A key already on the board SHALL NOT be added twice.

#### Scenario: Revision step
- **WHEN** `card_add` is called with key `revision-1` and title « Révision de la fiche V2 »
- **THEN** the card is added after the last step, and the same call again answers that the key is already on the board

### Requirement: Sub-tasks made by the agent
A card the agent creates on the board outside the process steps, as a sub-task feeding a step (a parent of a later card), SHALL stay where it is when the board is made up to date: linking it after the last step would make a cycle, which Hermes refuses. Reading the board SHALL never fail because of such a card.

#### Scenario: Four analyses feeding « faisabilite »
- **WHEN** the phase-2 board holds four sub-tasks without parents that are parents of `faisabilite`, and the project is resumed
- **THEN** the board is read, its steps are listed in order, and no link is added to the sub-tasks

### Requirement: No assignee on cards
The cards SHALL be created without an assignee, so that Hermes runs no agent on them by itself. `kanban.default_assignee` SHALL stay unset in Hermes's configuration.

#### Scenario: Board created
- **WHEN** a phase board is created
- **THEN** none of its cards has an assignee

### Requirement: The user accepts every step change
In every phase, the move from one step to the next SHALL be approved by the user in one question, after seeing the step's summaries. When the step's work is done, the agent SHALL call `uqac_project` `step_summary` with the written summary (`summary`) and the same told aloud (`audio`): the tool SHALL write `<phase>/audio/<NN>-<key>-resume.md` and record `<phase>/audio/<NN>-<key>.mp3` with its `.txt`. The tool SHALL return the text of the question to ask: the written summary as plain text (no markdown, tables as lines), then « Étape <n> : Les résumés écrit et audio sont-ils justes, et passe-t-on à l'étape suivante ? ». The agent SHALL ask it word for word with `clarify`, in one question, so that the user always sees what they approve, choices exactly « Accepter et continuer », « Corriger le résumé », « Revenir sur cette étape », « Pause : on continue plus tard »; « Corriger le résumé » SHALL lead to a new `step_summary` and the same question. `card_done` SHALL refuse to finish a step without its written summary or without `gate` = « Accepter… »; an approval step whose last question already is the user's decision (« Approuver » or « Modifier ») SHALL pass that decision as `gate`, with its `audio`. `card_gate` SHALL record « Revenir sur cette étape » (with what the user wants changed) or « Pause » and note it on the step's card, which stays current. Every gate (questions, choices, answers) SHALL be appended to `<phase>/userreference/<AAAAMMJJ>_<Phase>_Questions-Reponses_Passages-etapes.md`. An approval step has no `step_summary`: `card_done` SHALL write its `<NN>-<key>-resume.md` from the decision, its summary and its spoken text, so every step has both summaries.

#### Scenario: Step finished without its summaries
- **WHEN** the agent calls `card_done` on « initialisation » before `step_summary`
- **THEN** the step stays current and the tool tells the agent to write and record the step's summaries first

#### Scenario: No answer yet
- **WHEN** the summaries exist but the agent calls `card_done` without `gate`, or with « Pause… »
- **THEN** the step stays current and the tool tells the agent to ask the step gate

#### Scenario: The user approves the step
- **WHEN** the user answers « Accepter et continuer »
- **THEN** `card_done` finishes the step, the next becomes current with no other question, and the answer is in the step gates file

#### Scenario: The user comes back to a step
- **WHEN** the user answers « Revenir sur cette étape » and asks to add a quote to the documents
- **THEN** `card_gate` records the answer and the request in the step gates file, notes it on the card, and the agent redoes the step, its summaries and the question

#### Scenario: The summary is in the question
- **WHEN** `step_summary` receives a summary with bold text, a list and a table
- **THEN** its answer holds the question to ask, with the whole summary as plain text

### Requirement: Each finished phase is summed up
Once the last step of a phase is done, the agent SHALL call `uqac_project` `phase_summary` with `phase`, `summary` and `audio` (10 to 16 spoken sentences): the tool SHALL write `<phase>/audio/00-phase-resume.md` and record `<phase>/audio/00-phase.mp3` with its `.txt`. It SHALL refuse a phase that is not finished. `start_phase` SHALL refuse the next phase while the finished one has no summary; a recording that failed does not block it, its text is enough. `resume` SHALL list the finished phases without a summary.

#### Scenario: Next phase asked too early
- **WHEN** every step of phase 1 is done and the agent calls `start_phase` for phase 2 without `phase_summary`
- **THEN** the project stays in phase 1 and the tool asks for the summary of phase 1

#### Scenario: Project finished before this rule
- **WHEN** a project whose phase 1 has no summary is resumed in phase 2
- **THEN** `resume` lists phase 1 under « Phases terminées sans résumé de phase »

### Requirement: The agent speaks French
The agent SHALL write to the user in French in every chat, after a resume too. Its instructions and the answer of `resume` SHALL say so.

#### Scenario: Resumed in a new chat
- **WHEN** a project is resumed
- **THEN** the answer of `resume` tells the agent to write to the user in French

### Requirement: The facts of a phase are asked once
Phases 1 to 3 SHALL list in `agents/phases.yaml` (`facts`) the facts their document needs. `uqac_project` `facts` SHALL list them with what was said of each, and what was said in the earlier phases; with `facts` = [{`fact`, `state`, `value`, `who`}] it SHALL write each one as known (with its value), « Je ne sais pas » or « À demander » (with who to ask) in `<phase>/userreference/<AAAAMMJJ>_<Phase>_Faits.md`, keep the facts not named and any text around the table, and save nothing when one entry is invalid. `start_phase` SHALL tell the agent to do it first. The agent SHALL ask only the facts the project's files do not establish, once, at the start of the phase, and SHALL NOT ask again about a fact the user does not know: it is « À préciser » in the document. `resume` SHALL list the facts and where each stands.

#### Scenario: A fact the user does not know
- **WHEN** the user answers « Je ne sais pas » for the budget at the start of phase 2
- **THEN** the facts file says so, `resume` tells the agent not to ask it again, and the dossier says « À préciser »

#### Scenario: Someone else has the answer
- **WHEN** the user answers « Demander à quelqu'un » and names the finance service
- **THEN** the facts file keeps who to ask, and the agent asks once at the next resume whether the answer arrived

### Requirement: The phase diagrams follow the steps
The diagrams of `docs/diagrams/hermes command workflow` for phases 1 to 6 SHALL be exactly what `scripts/phase-diagrams.py` generates, with one band per step of `agents/phases.yaml`, in order, under its number and key. A check SHALL fail otherwise.

#### Scenario: A step is added
- **WHEN** a step is added to `agents/phases.yaml` and the diagram script is not changed
- **THEN** the check `phase_diagrams` fails and names the phase

### Requirement: Missing steps added on resume
Creating a board again, or resuming a project, SHALL add the missing steps of `agents/phases.yaml` in order, after the existing ones, without duplicating a card. A board made before its steps were chained SHALL take over the state of its old card: `entree` by `documents`, `revue` and `depart`, `details` by `relecture`, `valider-details` by `besoins-portee`. Old cards merged into one step SHALL give it their state: `nom-dossier` and `documents` become `initialisation`, done when both were done; the old cards are archived. A step's spoken summary recorded under its old number SHALL still be found by its key.

#### Scenario: Old phase 3 board
- **WHEN** a project resumes whose phase 3 board holds the old cards `details` and `valider-details`
- **THEN** the eight current cards of phase 3 are added in order, the old cards are archived, and a done old card makes its replacement done

#### Scenario: Old phase 1 board
- **WHEN** a project resumes whose phase 1 board still holds `nom-dossier` and `documents`, both done
- **THEN** the card `initialisation` is added first and done, the two old cards are archived, and « Revue des documents » keeps its recording `03-revue.mp3`

### Requirement: Phase 5 repeats its steps for each milestone
`milestones` SHALL record the execution's milestones, in order, in the project's `AGENTS.md` (« Jalons de l'exécution »). No step of phase 5 SHALL be finished before that. When the last step of a milestone is done, the steps of the next one SHALL be added to the board with the keys `<step>-<n>` and the titles « Jalon <n> · … », and take the goal and files of the step they repeat. The phase SHALL be finished, and its summary accepted, only after the last milestone, and `start_phase` 6 SHALL be refused before. The milestones not begun yet can be changed; those begun cannot be removed.

#### Scenario: First of two milestones approved
- **WHEN** `approbation` is done and two milestones are recorded
- **THEN** `travaux-2` is the current step, and neither `phase_summary` nor `start_phase` 6 is accepted

### Requirement: Board of the execution's tasks
`task_board` SHALL create the board `<project slug>-5-taches` from the backlog's tasks, one unassigned card per task with its milestone, chained in the order given or after the tasks it names, and SHALL update them (done with a result, reopened, a note). Called again with the same tasks it SHALL create nothing twice. The whole list SHALL be checked before anything is written. Without tasks it SHALL say where each stands, by milestone. Restarting phase 5 or an earlier one SHALL empty this board, and deleting the project SHALL delete it.

#### Scenario: A task without a milestone
- **WHEN** one new task of the list has no milestone
- **THEN** the answer names it and no board or card is created

### Requirement: Board naming
The board SHALL be named `<project slug>-<phase folder>`, for example `evaluation-vmware-1-fiche-initiative`, with the phase folder as its default workspace, and `AGENTS.md` SHALL name it « Tableau kanban : … ».

#### Scenario: Phase 1 board
- **WHEN** a project named « Évaluation VMware » is created
- **THEN** its board is `evaluation-vmware-1-fiche-initiative` and `AGENTS.md` names it
