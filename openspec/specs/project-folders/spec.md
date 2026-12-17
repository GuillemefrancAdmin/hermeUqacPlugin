# project-folders Specification

## Purpose
Defines where Hermes projects live on disk and what a project folder contains, so agents and people find the same files in every project. These folders are user data: they are never part of this repository.

## Requirements

### Requirement: Projects root
All Hermes projects SHALL be created under one projects root: `D:\Github\hermesProject` on this PC, or the folder given to the installer with `-ProjectsRoot` elsewhere. Each project SHALL have its own sub-folder named in camelCase (accents removed, first word lowercase, no spaces or symbols).

#### Scenario: Two projects
- **WHEN** projects « Edison Battery » and « LIMS » exist
- **THEN** their folders are `<root>\edisonBattery` and `<root>\lims`

### Requirement: Folder is the project's primary folder
Each project's folder SHALL be attached to the Hermes project as its primary folder (`hermes project show <slug>` prints `primary: <folder>`) and SHALL be the default workdir of the project's Kanban board.

#### Scenario: Folder lost
- **WHEN** `hermes project show <slug>` shows no primary folder
- **THEN** it is restored with `hermes project add-folder <slug> "<folder>" --primary`

### Requirement: Standard files
A project folder SHALL use the standard file names listed in Reference when such a file exists. Every other file or folder created in a project SHALL be named in camelCase (for example `demoQuestionsRedFlags.md`, `etudeMarche/`).

#### Scenario: Agent writes a comparison
- **WHEN** an agent writes a comparison of LIMS solutions
- **THEN** it saves it as a camelCase file in the project folder, such as `comparatifSolutions.md`

### Requirement: Not in git with the customisations
Project folders SHALL NOT be stored in this repository. A project may have its own git repository if the user wants one.

#### Scenario: Backing up a project
- **WHEN** the user wants a project under version control
- **THEN** it gets its own repository in its own folder, not a sub-folder of hermeUqacPlugin

## Reference

Standard project files:

| File | Content |
|---|---|
| `AGENTS.md` | Project instructions for agents: subject, goal, notebook id, board slug, task rules (from the kickoff template) |
| `ANALYSIS.md` | The French deep analysis |
| `briefingAudio.mp3` | The French audio briefing |
| `DECISIONS.md` | Decisions taken, when used |
| `README.md` | Human overview, when used |
| `.hermes-project/` | Projects Hub's own notes for the project (managed by the plugin) |
