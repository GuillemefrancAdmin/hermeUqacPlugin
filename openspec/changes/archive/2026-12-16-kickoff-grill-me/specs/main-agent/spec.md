## MODIFIED Requirements

### Requirement: The chat agent delegates all work
The default profile's chat agent SHALL NOT do work itself. It SHALL only talk with the user, ask one question when a request is unclear (or, when starting a new project, the Cadrage rounds of the project-kickoff skill with grill-me), load skills, use memory, create and follow delegations (`delegate_task` and the `kanban_*` tools), summarise results, and run the project-kickoff setup. Web searches, file reads and writes, commands, code, documents and analyses SHALL be delegated.

#### Scenario: User asks for a document
- **WHEN** the user asks in the chat for a comparison document
- **THEN** the chat agent delegates it and does not call web or file tools itself

#### Scenario: Unclear request
- **WHEN** the request is ambiguous
- **THEN** the chat agent asks one question before delegating

#### Scenario: New project
- **WHEN** the user asks to create a new project
- **THEN** the chat agent asks the Cadrage rounds before creating it
