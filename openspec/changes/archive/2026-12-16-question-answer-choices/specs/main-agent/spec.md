## ADDED Requirements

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
