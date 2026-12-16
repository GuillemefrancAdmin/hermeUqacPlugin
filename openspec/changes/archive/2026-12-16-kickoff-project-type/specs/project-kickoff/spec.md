## ADDED Requirements

### Requirement: Project type asked
For a new project, the agent SHALL ask whether it is a UQAC project or a private project, as the first question of the Cadrage, with no recommendation. It SHALL ask it even when the user says « sans questions » (then as the only question), SHALL skip it only when the request already says « UQAC » or « privé », and SHALL NOT take « vas-y » as an answer to it. The type (`UQAC` or `Privé`) SHALL be written in the AGENTS.md header and in the analysis card's Cadrage.

#### Scenario: Request without the type
- **WHEN** the user writes « crée un projet sur X, sans questions »
- **THEN** the agent asks only « projet UQAC ou projet privé ? » and creates the project after the answer

#### Scenario: Request with the type
- **WHEN** the user writes « crée un projet UQAC sur X »
- **THEN** the agent does not ask the type and AGENTS.md shows « Type : UQAC »
