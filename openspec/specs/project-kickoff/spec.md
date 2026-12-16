# project-kickoff Specification

## Purpose
Turns a short request such as « crée un nouveau projet sur la batterie Edison », after a short interview with the user (Cadrage), into a complete Hermes project: folder, SourceBook notebook, Kanban board, AGENTS.md, and a deep analysis started in the background. Implemented by `skills/project-kickoff` (SKILL.md part A, scripts, templates/AGENTS.md).

## Requirements

### Requirement: Start from a minimal request
The agent SHALL take the project name and subject from the request. Before creating anything for a new project, it SHALL run the Cadrage (next requirement), unless the user says « sans questions » or « juste crée le projet », the project already exists, or the kickoff runs from a Kanban worker; the goal then defaults to « Comprendre le sujet et décider de la suite ».

#### Scenario: Short request
- **WHEN** the user writes « create a new project on the edison battery »
- **THEN** the agent starts the Cadrage and creates nothing yet

#### Scenario: User wants no questions
- **WHEN** the user writes « crée le projet UQAC X, sans questions »
- **THEN** the agent creates the project in the same turn with the default goal

### Requirement: Cadrage with grill-me
The Cadrage SHALL load the official `grill-me` skill (load name `software-development/grill-me`, because `nox-grill-me` declares the same name) and SHALL ask rounds of at most 5 numbered questions in French, each with 2 to 4 lettered choices (A to D) and a recommended letter, about the user's intent only, without other tool calls. « vas-y » SHALL adopt the remaining recommendations. The Cadrage SHALL end with a synthesis; part A SHALL start once the user confirms.

#### Scenario: First round
- **WHEN** the Cadrage starts
- **THEN** the agent asks at most 5 questions, each with lettered choices and a recommendation, and ends its turn

#### Scenario: User answers with letters
- **WHEN** the user answers « 2B, 3A »
- **THEN** the agent takes choice B for question 2 and choice A for question 3

#### Scenario: User accepts the recommendations
- **WHEN** the user answers « vas-y » to a round
- **THEN** the agent adopts the open recommendations, shows the synthesis and starts part A after confirmation, without another round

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

### Requirement: Cadrage until every point is clear
The Cadrage SHALL have no limit on the number of rounds. The agent SHALL keep asking until the goal, scope in and out, audience, constraints, deadline, expected deliverable and existing sources each have a clear answer; no answer, a vague answer or a contradiction is not clear.

#### Scenario: Vague answer
- **WHEN** the user answers « on verra » about the deadline after the third round
- **THEN** the agent asks a fourth round about the deadline instead of moving to the synthesis

### Requirement: Analysis delegated to the background
Unless the user asked to only create the project, the kickoff SHALL create the « Analyse approfondie » card with `scripts/delegate_analysis.py` (assignee `researcher`, workspace = the folder, status ready, the Cadrage in one line as `--brief` when there is one) and SHALL end the chat turn without researching.

#### Scenario: Normal kickoff
- **WHEN** the project, notebook and board exist
- **THEN** a ready « Analyse approfondie » card is on the project board and the chat reply announces that ANALYSIS.md and briefingAudio.mp3 will arrive in the folder

#### Scenario: Script run twice
- **WHEN** `delegate_analysis.py` is run again for the same project
- **THEN** no duplicate card is created

### Requirement: Cadrage recorded in the project
The goal from the Cadrage SHALL be the project goal, and the Cadrage synthesis SHALL be written in the « Cadrage » section of the project's AGENTS.md (template placeholder `{{CADRAGE}}`; « Aucun cadrage » when skipped).

#### Scenario: Project created after a Cadrage
- **WHEN** the user confirmed the Cadrage synthesis
- **THEN** AGENTS.md has a « Cadrage » section with the decisions and the analysis card body carries the same Cadrage

### Requirement: Project type asked
For a new project, the agent SHALL ask, as the first Cadrage question, « A. Projet UQAC » or « B. Projet personnel », with no recommendation. It SHALL ask it even with « sans questions » (then alone), SHALL skip it only when the request says « UQAC », « personnel » or « perso », and SHALL NOT take « vas-y » as an answer. The type (`UQAC` or `Personnel`) SHALL be written in the AGENTS.md header and in the analysis card's Cadrage.

#### Scenario: Request without the type
- **WHEN** the user writes « crée un projet sur X, sans questions »
- **THEN** the agent asks only « projet UQAC ou projet personnel ? » with the choices A and B, and creates the project after the answer

#### Scenario: Request with the type
- **WHEN** the user writes « crée un projet UQAC sur X »
- **THEN** the agent does not ask the type and AGENTS.md shows « Type : UQAC »

### Requirement: Analysis questions carry answer choices
The « Questions pour l'utilisateur » section of `ANALYSIS.md`, and the questions in the analysis card's result, SHALL give each question 2 to 4 numbered answer choices, the recommended one first and marked « (recommandé) ».

#### Scenario: Analysis written
- **WHEN** the worker writes the questions section of ANALYSIS.md
- **THEN** each question is followed by numbered choices, one marked « (recommandé) »
