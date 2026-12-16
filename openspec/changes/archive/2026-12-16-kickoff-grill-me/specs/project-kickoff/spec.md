## MODIFIED Requirements

### Requirement: Start from a minimal request
The agent SHALL take the project name and subject from the request. Before creating anything for a new project, it SHALL load the official `grill-me` skill (load name `software-development/grill-me`, because `nox-grill-me` declares the same name) and interview the user (« Cadrage »): at most 3 rounds of at most 5 numbered questions, each with a recommended answer, in French, about the user's intent only (goal, scope in and out, audience, constraints, deadline, expected deliverable, sources the user already has), without calling tools. When the user answers « vas-y » (or similar), the remaining recommendations SHALL be adopted. The agent SHALL end with a synthesis of the decisions and start part A once the user confirms. It SHALL skip the Cadrage when the user says « sans questions » or « juste crée le projet », when the project already exists, and when the kickoff runs from a Kanban worker; the goal then defaults to « Comprendre le sujet et décider de la suite ».

#### Scenario: Short request
- **WHEN** the user writes « create a new project on the edison battery »
- **THEN** the agent loads grill-me, asks a first round of at most 5 questions with recommendations, and creates nothing yet

#### Scenario: User accepts the recommendations
- **WHEN** the user answers « vas-y » to a round
- **THEN** the agent adopts the open recommendations, shows the synthesis and starts part A after confirmation, without another round

#### Scenario: User wants no questions
- **WHEN** the user writes « crée le projet X, sans questions »
- **THEN** the agent creates the project in the same turn with the default goal

### Requirement: Analysis delegated to the background
Unless the user asked to only create the project, the kickoff SHALL create the « Analyse approfondie » card with `scripts/delegate_analysis.py` (assignee `researcher`, workspace = the folder, status ready, the Cadrage in one line as `--brief` when there is one) and SHALL end the chat turn without researching.

#### Scenario: Normal kickoff
- **WHEN** the project, notebook and board exist
- **THEN** a ready « Analyse approfondie » card is on the project board and the chat reply announces that ANALYSIS.md and briefingAudio.mp3 will arrive in the folder

#### Scenario: Script run twice
- **WHEN** `delegate_analysis.py` is run again for the same project
- **THEN** no duplicate card is created

## ADDED Requirements

### Requirement: Cadrage recorded in the project
The goal from the Cadrage SHALL be the project goal, and the Cadrage synthesis SHALL be written in the « Cadrage » section of the project's AGENTS.md (template placeholder `{{CADRAGE}}`; « Aucun cadrage » when skipped).

#### Scenario: Project created after a Cadrage
- **WHEN** the user confirmed the Cadrage synthesis
- **THEN** AGENTS.md has a « Cadrage » section with the decisions and the analysis card body carries the same Cadrage
