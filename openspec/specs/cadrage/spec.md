# cadrage Specification

## Purpose
`/uqac cadrage [projet]` starts the Cadrage (grill) of a UQAC project in a chat with a UQAC agent. The agent then runs the procedure from its instructions.

## Requirements

### Requirement: Start the Cadrage in a UQAC agent chat
`/uqac cadrage` SHALL queue a user turn in the calling chat, in French, that asks the agent to start the Cadrage. With a project name, the turn names that project. Without one, it asks the agent to first ask which project, proposing the UQAC projects it finds.

#### Scenario: Cadrage with a project name
- **WHEN** the user types `/uqac cadrage Site web` in a `uqac` agent chat
- **THEN** the chat receives "Lance le cadrage (grill) du projet UQAC « Site web »…", and the command replies "Cadrage started."

### Requirement: Only in bundled agents
`/uqac cadrage` SHALL work only in a chat with an installed bundled agent.

#### Scenario: Cadrage in another agent
- **WHEN** the user types `/uqac cadrage` in the default agent
- **THEN** the command answers: type `/uqac cadrage` in a chat with a UQAC agent (Agents → uqac)

#### Scenario: Turn refused
- **WHEN** Hermes refuses to start the turn
- **THEN** the command tells the user to run `/uqac init`, approve what it lists, then restart Hermes Desktop
