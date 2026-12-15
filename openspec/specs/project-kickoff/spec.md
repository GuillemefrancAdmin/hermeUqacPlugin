# project-kickoff Specification

## Purpose
Turns a short request such as « crée un nouveau projet sur la batterie Edison » into a complete Hermes project: folder, SourceBook notebook, Kanban board, AGENTS.md, and a deep analysis started in the background. Implemented by `skills/project-kickoff` (SKILL.md part A, scripts, templates/AGENTS.md).

## Requirements

### Requirement: Start from a minimal request
The agent SHALL take the project name, subject and goal from the request and SHALL NOT ask questions unless the subject itself is unclear. When no goal is given it SHALL use « Comprendre le sujet et décider de la suite ».

#### Scenario: Short request
- **WHEN** the user writes « create a new project on the edison battery »
- **THEN** the agent creates the project « Edison Battery » without asking for a goal or a folder

### Requirement: Project folder
The project folder SHALL default to `<projects root>\<folderName>`, where the projects root is `D:\Github\hermesProject` unless the installer was given another one, and `folderName` is the name in camelCase with accents removed. The agent SHALL state the folder in its reply and SHALL use another path only when the user gives one. If the folder exists and is not empty, the agent SHALL ask before writing in it.

#### Scenario: Folder name
- **WHEN** the project is named « Étude marché: vélos »
- **THEN** the folder is `<projects root>\etudeMarcheVelos` and the project slug is `etude-marche-velos`

### Requirement: One notebook and one board per project
The kickoff SHALL create (or reuse, by title) one SourceBook notebook and one Kanban board per project. The board slug SHALL equal the project slug (kebab-case), have the project folder as default workdir, and be bound to the project.

#### Scenario: Existing notebook
- **WHEN** a notebook with the project's title already exists
- **THEN** it is reused and its id is written into AGENTS.md

### Requirement: Folder attached to the project
After creating the project, the kickoff SHALL verify that `hermes project show <slug>` prints `primary: <folder>`. If not, it SHALL attach the folder as primary and verify again, and SHALL NOT continue with a project that has no folder.

#### Scenario: Folder missing after creation
- **WHEN** the project was created but `hermes project show` lists no primary folder
- **THEN** the kickoff runs `hermes project add-folder <slug> "<folder>" --primary`, checks again, and stops with an error if it is still missing

### Requirement: AGENTS.md written through the approval gate
The kickoff SHALL write `AGENTS.md` from `templates/AGENTS.md` with every placeholder replaced, in its own step, after telling the user to approve the prompt. It SHALL NOT overwrite an existing AGENTS.md (only append missing sections) and SHALL NOT retry or bypass a refused or timed-out approval.

#### Scenario: Approval times out
- **WHEN** the user does not approve the AGENTS.md write
- **THEN** the kickoff continues without it and tells the user how to ask for it again

### Requirement: Analysis delegated to the background
Unless the user asked to only create the project or to analyse in the chat, the kickoff SHALL create the « Analyse approfondie » card with `scripts/delegate_analysis.py` (assignee `researcher`, workspace = the folder, status ready) and SHALL end the chat turn without researching.

#### Scenario: Normal kickoff
- **WHEN** the project, notebook and board exist
- **THEN** a ready « Analyse approfondie » card is on the project board and the chat reply announces that ANALYSIS.md and briefingAudio.mp3 will arrive in the folder

#### Scenario: Script run twice
- **WHEN** `delegate_analysis.py` is run again for the same project
- **THEN** no duplicate card is created
