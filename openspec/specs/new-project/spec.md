# new-project Specification

## Purpose
`/uqac newProject` starts a UQAC project in a chat with a UQAC agent: the agent asks the project's name and folder, the plugin creates the project folder with one folder per LGGRI phase and registers it in Hermes projects, and the agent then writes the fiche d'initiative.

## Requirements

### Requirement: Start in a UQAC agent chat
`/uqac newProject` SHALL take no argument. In a chat with an installed bundled agent, it SHALL queue a user turn (French) that asks the agent to request the project's name and the full path of the folder to create it in, call the `uqac_project` tool, then follow the `fiche-initiative` skill.

#### Scenario: In the uqac agent
- **WHEN** the user types `/uqac newProject` in a `uqac` agent chat
- **THEN** the command replies "New UQAC project: the agent asks for its name and folder." and the agent asks for the name, then the folder

#### Scenario: In another agent
- **WHEN** the user types `/uqac newProject` in the default agent
- **THEN** the command answers: type `/uqac newProject` in a chat with a UQAC agent (Agents → uqac), and nothing is created

### Requirement: The agent never invents the name or the folder
The agent SHALL use only the name and the folder the user gave. The `uqac_project` tool SHALL be called with exactly those values.

### Requirement: Project folder
`uqac_project` with `{"action": "create", "name", "parent"}` SHALL create `<parent>/<name>/` containing:
- `AGENTS.md`, whose header carries « Type : UQAC », the project name, « Phase courante : 1 · Fiche d'initiative » and the creation date;
- `0Commun/correspondance/`, for the project's correspondence;
- one folder per LGGRI phase: `1-fiche-initiative/`, `2-dossier-opportunite/`, `3-dossier-affaires/`, `4-planification/`, `5-realisation/`, `6-cloture/`. Each phase folder SHALL hold that phase's deliverables, and a `userreference/` subfolder for the questions asked to the user and their answers, one file per theme (`<yyyymmdd>_<Phase>_Questions-Reponses_<Theme>.md`). `uqac_project` SHALL start `1-fiche-initiative/userreference/<yyyymmdd>_FI_Questions-Reponses_1-Projet.md` with the two questions asked before the project existed (its name and its folder) and the user's answers.

Characters Windows refuses in a folder name (`< > : " / \ | ? *`) SHALL become `-`.

#### Scenario: Project created
- **WHEN** the user names the project « Évaluation VMware » and the folder `C:\Users\me\Documents\UQAC-Projets`
- **THEN** `C:\Users\me\Documents\UQAC-Projets\Évaluation VMware\` exists with `AGENTS.md`, `0Commun\correspondance\` and the six phase folders

### Requirement: Nothing is created on a bad request
The tool SHALL create nothing, and say why, when the name is empty, the folder is not a full path, the folder does not exist, or `<parent>/<name>` already exists.

#### Scenario: Folder already exists
- **WHEN** `<parent>/<name>` already exists
- **THEN** the tool answers that it already exists and asks for another name or folder, and changes nothing

### Requirement: Registered in Hermes projects
After creating the folder, the tool SHALL register it as a project of the calling agent (`hermes_cli.projects_db.create_project`, name = the project name, primary path = the folder). If registration fails, the folder SHALL stay and the tool SHALL say so.

### Requirement: Deliverables saved by phase
Each phase SHALL save its deliverables in its own folder, as new versions (V1, V2…), never overwriting one. The fiche d'initiative goes in `1-fiche-initiative/`. When the user approves it, the agent SHALL call `uqac_project` `start_phase` with phase 2, which sets « Phase courante » in `AGENTS.md` to « 2 · Dossier d'opportunité ».

### Requirement: One kanban board per phase
At the start of each LGGRI phase, the plugin SHALL create a Hermes kanban board for it, named `<project slug>-<phase folder>` (for example `evaluation-vmware-1-fiche-initiative`), with the phase folder as its default workspace. It SHALL hold one card per task listed for that phase in `agents/phases.yaml`. The cards SHALL have no assignee, so no agent runs them on its own. Creating a board again SHALL NOT duplicate its cards. `AGENTS.md` SHALL name the current board (« Tableau kanban : … »).
- `uqac_project` `create` SHALL create the board of phase 1 and mark its card `nom-dossier` done.
- `uqac_project` `start_phase` (`project`, `phase`) SHALL set « Phase courante » and « Tableau kanban » in `AGENTS.md` and create that phase's board. The agent SHALL call it when the user approves the previous phase.
- `uqac_project` `card_done` (`project`, `phase`, `card`, `summary`) SHALL move that card to Done.

#### Scenario: Fiche d'initiative approved
- **WHEN** the user approves the fiche d'initiative
- **THEN** the card `approbation` of phase 1 is done, `AGENTS.md` shows « Phase courante : 2 · Dossier d'opportunité », and the board `<project>-2-dossier-opportunite` exists with the seven cards of phase 2, the first being `sourcebook` (the project's SourceBook notebook: `uqac_project` `create_sourcebook`, then a deep research of the current best solutions for this type of project)

### Requirement: Spoken summary of each step
Every `card_done` from the agent SHALL carry `audio`: what was done in the step, told in French in 4 to 8 spoken sentences. The plugin SHALL write it as `<phase folder>/audio/<NN>-<card>.txt` (announced by the project, the phase and the step) and record it as `<NN>-<card>.mp3`, NN being the step's number on the board ([`step_audio.py`](../../../step_audio.py)): Edge's voice `fr-CA-SylvieNeural`, else Hermes's `text_to_speech`, else a French Windows voice (`.wav`).
- A step SHALL be done even when no voice could be made; the reply then says ⚠ and the transcript stays.
- `card_audio` (`card`, `audio`) SHALL record or redo the summary of a step already done.
- `resume` SHALL list the steps done without a summary; the agent SHALL make them with `card_audio`.
- The UQAC Projets page SHALL show « ▶ Écouter » on each done card that has one; it opens the file in Windows (`POST /workspace/{id}/open`, `what: audio`).
- `restart_phase` archives the phase's `audio/` folder with its other files.

#### Scenario: Step done
- **WHEN** the agent calls `card_done` for `besoins-portee` of phase 3 with `audio`
- **THEN** `3-dossier-affaires/audio/02-besoins-portee.mp3` and `.txt` exist and the card shows « ▶ Écouter »

### Requirement: Dossier d'affaires (phase 3)
When the user approves the dossier d'opportunité, the agent SHALL call `start_phase` with phase 3. Its board SHALL hold eight cards, in order: `relecture`, `besoins-portee`, `comparer`, `choisir`, `benefices-risques`, `efforts-couts`, `redaction`, `approbation`. The agent SHALL follow the skill `dossier-affaires`. It SHALL re-read the approved dossier d'opportunité and the SourceBook notebooks before any question. It SHALL compare the solutions, the statu quo included, and let the user choose the recommended one. `uqac_project` `write_affaires` SHALL write `3-dossier-affaires/DA_<yyyymmdd>_<title>_V<n>.docx` on the SCT's « Dossier d'affaires allégé » template, never overwriting a version.
- The tool SHALL compute every total, percentage and risk gravity.
- It SHALL report what does not follow the SCT guide: no authorization criterion; not 4 to 8 milestones; no execution start; no statu quo; not exactly one recommended solution; no benefit; no risk; reserves outside 15 % to 20 %; an annual split or a funding that does not equal the costs.
- `read_affaires` SHALL read the user's Word comments.
- A phase-3 board made before these cards SHALL get them on resume. Its old cards `details` and `valider-details` SHALL be archived, and a done one SHALL carry over as the first new step done.

#### Scenario: Dossier d'opportunité approved
- **WHEN** the user approves the dossier d'opportunité
- **THEN** `AGENTS.md` shows « Phase courante : 3 · Dossier d'affaires » and the board `<project>-3-dossier-affaires` exists with its eight cards, the first being `relecture`

#### Scenario: Costs that do not balance
- **WHEN** `write_affaires` receives an annual split whose execution total differs from the execution cost of 5.1
- **THEN** the dossier is saved and the reply lists « 5.2 : … les deux doivent être égaux »

### Requirement: UQAC Projets page with one tab per phase
The plugin SHALL add a « UQAC Projets » page to the Hermes Desktop sidebar (`desktop/plugin.js`, route `/uqac-projets`); the Projects Hub plugin is not required. Projects are Hermes's own projects (`hermes_cli.projects_db`). It SHALL list the UQAC projects; a project SHALL open on one tab per LGGRI phase, the current phase first. Each tab SHALL show the phase's status (done, current or upcoming, from « Phase courante » in `AGENTS.md`) and the cards of its kanban board with their status. A phase whose board does not exist yet SHALL say how many cards it will get. The data SHALL come from `GET /workspace/{id}/phases`, which SHALL never create a board. New content SHALL be addable to every tab as one more section, without changing the tabs.

#### Scenario: Project in phase 1
- **WHEN** the user opens the UQAC page on a project in phase 1
- **THEN** the tab « 1 · Fiche d'initiative » is selected, marked current, with the cards of its board; the tabs 2 to 6 are marked upcoming
