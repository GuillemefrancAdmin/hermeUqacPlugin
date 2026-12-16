# main-agent Specification

## Purpose
The default profile's chat agent is an orchestrator: it talks with the user and hands every piece of work to another agent (a `delegate_task` subagent or a Kanban worker), then reports the result. Implemented by `profiles/default/SOUL.md` (« Délégation »), deployed by `scripts/Deploy-HermesCustom.ps1`.

## Requirements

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

### Requirement: Short work goes to a subagent
Short work whose result is expected in the same conversation SHALL go to one `delegate_task` call (at most 3 parallel tasks), whose `context` carries everything the subagent needs, including « écris en français » and the camelCase file naming rule. After delegating, the chat agent SHALL say what it handed over and end its turn.

#### Scenario: Quick question needing a tool
- **WHEN** the user asks what a file in the project says
- **THEN** a `delegate_task` subagent reads it and the chat agent summarises the answer in French

### Requirement: Long work goes to a Kanban card
Long work, deep research and project tasks SHALL go to a Kanban card on the project's board with a short title, a body of at most 6 lines and an assignee (`researcher` for research, `default` otherwise). The card SHALL be created ready when the user wants it done now, blocked otherwise. The chat agent SHALL give the card's title and end its turn.

#### Scenario: Research request in a project
- **WHEN** the user asks for a market study of the project's subject
- **THEN** a card assigned to `researcher` is created on the project's board and the chat agent gives its title and stops

### Requirement: Results and failures
When a delegated result returns, the chat agent SHALL check it answers the request and summarise it in French with the paths of produced files. It SHALL relaunch at most once when something is missing. After two failed delegations it SHALL tell the user and ask what to do, and SHALL NOT do the work itself.

#### Scenario: Subagent fails twice
- **WHEN** two delegations of the same task fail
- **THEN** the chat agent reports the failure and asks the user, without running the tools itself

### Requirement: Delegated runs of the default profile do the work
When the default profile runs a Kanban card or a cron job, it SHALL do the work itself; the delegation rule SHALL NOT apply.

#### Scenario: Card assigned to default
- **WHEN** a default-profile worker starts a ready card
- **THEN** it does the card's work instead of delegating it again

### Requirement: Instructions in the repository
The chat agent's instructions SHALL be `profiles/default/SOUL.md`, copied to `%LOCALAPPDATA%\hermes\SOUL.md` by `scripts/Deploy-HermesCustom.ps1`; the delegation rule SHALL be enforced by these instructions, not by removing tools (a subagent and a Kanban worker only get tools the profile has).

#### Scenario: Rule edited
- **WHEN** `profiles/default/SOUL.md` is edited and the deploy script is run
- **THEN** new chat sessions (`/new`) follow the new text, and the previous file is in `backups`

### Requirement: Questions with answer choices
Every question the default profile's agent asks the user (chat agent, subagent or Kanban worker) SHALL come with 2 to 4 answer choices, the recommended one first when there is one. The agent SHALL NOT ask an open question without choices.

#### Scenario: Unclear request in the chat
- **WHEN** a request is unclear and the chat agent needs one answer before delegating
- **THEN** it asks one question with 2 to 4 choices, the recommended one first

### Requirement: How choices are shown
When the `clarify` tool is available, the agent SHALL ask with it (at most 5 questions per call, no « Other » choice of its own, since the UI adds one). Otherwise (card comment, card result, plain message) it SHALL write the choices as a numbered list ending with « Autre : précisez ». A question that must have no recommendation SHALL be written as text, because `clarify` always marks its first choice as recommended.

#### Scenario: Worker needs a decision
- **WHEN** a Kanban worker of the default profile is stuck on a decision only the user can take
- **THEN** its card comment states the question followed by numbered choices and « Autre : précisez », and the card is blocked

#### Scenario: Question without a recommendation
- **WHEN** the agent asks the project type
- **THEN** it writes the question as text with the choices, without `clarify`
