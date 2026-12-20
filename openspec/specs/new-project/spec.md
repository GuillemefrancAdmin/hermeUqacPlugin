# new-project Specification

## Purpose
`/uqac newProject` starts a UQAC project in a chat with a UQAC agent: the agent asks the project's name and folder, the plugin creates the project folder with one folder per LGGRI phase and registers it in Projects Hub, and the agent then writes the fiche d'initiative.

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

### Requirement: Registered in Projects Hub
After creating the folder, the tool SHALL register it as a project of the calling agent (`hermes_cli.projects_db.create_project`, name = the project name, primary path = the folder). If registration fails, the folder SHALL stay and the tool SHALL say so.

### Requirement: Deliverables saved by phase
Each phase SHALL save its deliverables in its own folder, as new versions (V1, V2…), never overwriting one. The fiche d'initiative goes in `1-fiche-initiative/`. When the user approves it, the agent SHALL set « Phase courante » in `AGENTS.md` to « 2 · Dossier d'opportunité ».
