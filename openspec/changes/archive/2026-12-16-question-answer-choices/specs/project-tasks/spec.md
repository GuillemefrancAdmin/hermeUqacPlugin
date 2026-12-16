## ADDED Requirements

### Requirement: Questions on cards carry answer choices
A question to the user written on a card (comment or result), by any agent working in a project, SHALL list 2 to 4 numbered answer choices, the recommended one first, ending with « Autre : précisez ». The project's `AGENTS.md` template SHALL say so.

#### Scenario: Agent blocked on a project card
- **WHEN** an agent working on a project card needs a decision from the user
- **THEN** it comments the question with numbered choices and blocks the card
