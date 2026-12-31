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

#### Scenario: Folder not given
- **WHEN** the user has given the project's name but not yet its folder
- **THEN** the agent asks for the folder and does not call `uqac_project` `create` with a folder of its own choosing

### Requirement: Project folder
`uqac_project` with `{"action": "create", "name", "parent"}` SHALL create `<parent>/<name>/` containing:
- `AGENTS.md`, whose header carries « Type : UQAC », the project name, « Phase courante : 1 · Fiche d'initiative » and the creation date;
- `0Commun/correspondance/`, for the project's correspondence;
- one folder per LGGRI phase (`1-fiche-initiative/` to `6-cloture/`), each with `userreference/` and `userfileinput/`.

#### Scenario: Project created
- **WHEN** the user names the project « Évaluation VMware » and the folder `C:\Users\me\Documents\UQAC-Projets`
- **THEN** `C:\Users\me\Documents\UQAC-Projets\Évaluation VMware\` exists with `AGENTS.md`, `0Commun\correspondance\` and `1-fiche-initiative\`, `2-dossier-opportunite\`, `3-dossier-affaires\`, `4-planification\`, `5-realisation\`, `6-cloture\`

### Requirement: Safe folder name
Characters Windows refuses in a folder name (`< > : " / \ | ? *`) SHALL become `-`.

#### Scenario: Colon in the name
- **WHEN** the user names the project « Projet : VMware »
- **THEN** the folder is created as `Projet - VMware`

### Requirement: First questions and answers
Each phase's `userreference/` folder SHALL hold the questions asked to the user and their answers, one file per theme (`<yyyymmdd>_<Phase>_Questions-Reponses_<Theme>.md`). `uqac_project` `create` SHALL start `1-fiche-initiative/userreference/<yyyymmdd>_FI_Questions-Reponses_1-Projet.md` with the two questions asked before the project existed (its name and its folder) and the user's answers.

#### Scenario: Name and folder logged
- **WHEN** the project « Évaluation VMware » is created
- **THEN** its `1-fiche-initiative/userreference/` holds `<yyyymmdd>_FI_Questions-Reponses_1-Projet.md` with the name and folder questions and the user's answers

### Requirement: Nothing is created on a bad request
The tool SHALL create nothing, and say why, when the name is empty, the folder is not a full path, the folder does not exist, `<parent>/<name>` already exists, or the name gives kanban boards that already exist or belong to another UQAC project (a board name keeps the first 40 characters of the project name, without accents or capitals).

#### Scenario: Look-alike names
- **WHEN** a project has the same first 40 characters as an existing one, in any folder
- **THEN** the tool answers « Nothing created », names the project or the board, and asks for another name

#### Scenario: Folder already exists
- **WHEN** `<parent>/<name>` already exists
- **THEN** the tool answers that it already exists and asks for another name or folder, and changes nothing

### Requirement: Registered in Hermes projects
After creating the folder, the tool SHALL register it as a project of the calling agent (`hermes_cli.projects_db.create_project`, name = the project name, primary path = the folder). If registration fails, the folder SHALL stay and the tool SHALL say so.

#### Scenario: Registered
- **WHEN** `uqac_project` `create` succeeds
- **THEN** the reply says « ✓ Registered in Hermes projects as « <name> » (<id>). » and the project appears in the calling agent's projects

#### Scenario: Registration fails
- **WHEN** Hermes projects cannot be written
- **THEN** the folder stays and the reply says « ✗ Not registered in Hermes projects (…); add the folder there by hand. »

### Requirement: Deliverables saved by phase
Each phase SHALL save its deliverables in its own folder, as new versions (V1, V2…), never overwriting one. The fiche d'initiative goes in `1-fiche-initiative/`. When the user approves it, the agent SHALL call `uqac_project` `start_phase` with phase 2, which sets « Phase courante » in `AGENTS.md` to « 2 · Dossier d'opportunité ».

#### Scenario: Second version
- **WHEN** the fiche d'initiative is written again after a review while `FI_<yyyymmdd>_<title>_V1.docx` exists
- **THEN** the new fiche is saved as `V2` in `1-fiche-initiative/` and `V1` is unchanged

### Requirement: One kanban board per phase
At the start of each LGGRI phase, the plugin SHALL create a Hermes kanban board for it, named `<project slug>-<phase folder>` (for example `evaluation-vmware-1-fiche-initiative`), with the phase folder as its default workspace. It SHALL hold one card per task listed for that phase in `agents/phases.yaml`. The cards SHALL have no assignee, so no agent runs them on its own. Creating a board again SHALL NOT duplicate its cards. `AGENTS.md` SHALL name the current board (« Tableau kanban : … »).

#### Scenario: Board of phase 1
- **WHEN** `uqac_project` `create` makes the project « Évaluation VMware »
- **THEN** the board `evaluation-vmware-1-fiche-initiative` exists with one card per phase-1 step, the first card `initialisation` the current step (the agent finishes it once the reference documents are in), and `AGENTS.md` names it

### Requirement: Moving to the next phase
`uqac_project` `start_phase` (`project`, `phase`) SHALL set « Phase courante » and « Tableau kanban » in `AGENTS.md` (adding the lines when they are missing) and create that phase's board; the agent SHALL call it when the user approves the previous phase. `card_done` (`project`, `phase`, `card`, `summary`) SHALL move a card to Done (capability `phase-kanban`).

#### Scenario: Fiche d'initiative approved
- **WHEN** the user approves the fiche d'initiative
- **THEN** the card `approbation` of phase 1 is done, `AGENTS.md` shows « Phase courante : 2 · Dossier d'opportunité », and the board `<project>-2-dossier-opportunite` exists with the seven cards of phase 2, the first being `sourcebook` (the project's SourceBook notebook: `uqac_project` `create_sourcebook`, then a deep research of the current best solutions for this type of project)

### Requirement: Spoken summary of each step
Every `card_done` from the agent SHALL carry `audio`: what was done in the step, told in French in 4 to 8 spoken sentences. The plugin SHALL write it as `<phase folder>/audio/<NN>-<card>.txt`, NN being the step's number on the board, and record it as `<NN>-<card>.mp3` ([`step_audio.py`](../../../step_audio.py)): Edge's voice `fr-CA-SylvieNeural` (tried twice), else Hermes's `text_to_speech` only when its voice speaks French (never Hermes's default English Edge voice), else a French Windows voice (`.wav`). No recording SHALL be spoken by a voice that is not French. When Hermes's `config.yaml` names a speech server for the plugin (`plugins.entries.uqac-project-management.voice`: `provider`, a provider of `providers`, with `model`, `voice` and, if wanted, `language` and `seed`), that server SHALL be asked first (`POST <api>/audio/speech`), its key read from the provider's `key_env` and never written anywhere; when it fails, the voices above SHALL be used and the reply SHALL say so with ⚠.
The UQAC Projets page SHALL play it (capability `projects-page`).

#### Scenario: Step done
- **WHEN** the agent calls `card_done` for `besoins-portee` of phase 3 with `audio`
- **THEN** `3-dossier-affaires/audio/02-besoins-portee.mp3` and `.txt` exist and the phase's « Résumés audio » section shows « ▶ Écouter » for it

#### Scenario: The user's own speech server is stopped
- **WHEN** a speech server is set and does not answer
- **THEN** the summary is recorded with Edge's voice, and the reply says « ⚠ … Enregistré avec une autre voix »

### Requirement: Step done without a voice
A step SHALL be done even when no voice could be made; the reply then says ⚠ and the transcript stays.

#### Scenario: No voice available
- **WHEN** Edge, Hermes's speech and a French Windows voice all fail
- **THEN** the card is done, `<NN>-<card>.txt` exists, and the reply says « ⚠ Résumé audio non créé »

### Requirement: Spoken summary made again
`card_audio` (`card`, `audio`) SHALL record or redo the summary of a step already done. `resume` SHALL list the steps done without a written or spoken summary, in this phase and the earlier ones, and the agent SHALL make them with `step_summary` and `phase`, which asks no question for a step already done. `restart_phase` SHALL archive the phase's `audio/` folder with its other files.

#### Scenario: Missing summary
- **WHEN** `resume` finds a done step with no recording
- **THEN** it lists the step under « Étapes terminées sans résumé écrit ou audio » and the agent calls `step_summary` for it
