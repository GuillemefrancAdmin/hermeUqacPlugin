## ADDED Requirements

### Requirement: DO card for UQAC projects
When the project type is UQAC (AGENTS.md header or the card body), the analysis worker SHALL create, before completing its card, one blocked card « Rédiger le dossier d'opportunité (DO) » (assignee `default`, workspace = the project folder, no duplicate). Personal projects SHALL get no DO card.

Open question: the DO specialist agent is not built yet; once it is, the card should name its skill or profile and use it as assignee.

#### Scenario: UQAC project analysed
- **WHEN** the analysis of a UQAC project is finished
- **THEN** a blocked « Rédiger le dossier d'opportunité (DO) » card is on the board before the analysis card is marked done

#### Scenario: Personal project analysed
- **WHEN** the analysis of a personal project is finished
- **THEN** no DO card is created

### Requirement: DO card uses the DO specialist agent
The DO card's body SHALL tell the worker to write the DO from ANALYSIS.md and the Cadrage with the DO specialist agent of the `agentSpecialisteDo` project, and to comment and block the card if that agent is not available.

#### Scenario: DO agent missing
- **WHEN** the user unblocks the DO card before the DO specialist agent exists
- **THEN** the worker comments « Agent spécialiste DO pas encore disponible » and blocks the card without writing a DO
