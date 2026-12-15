## MODIFIED Requirements

### Requirement: Analysis delegated to the background
Unless the user asked to only create the project, the kickoff SHALL create the « Analyse approfondie » card with `scripts/delegate_analysis.py` (assignee `researcher`, workspace = the folder, status ready) and SHALL end the chat turn without researching.

#### Scenario: Normal kickoff
- **WHEN** the project, notebook and board exist
- **THEN** a ready « Analyse approfondie » card is on the project board and the chat reply announces that ANALYSIS.md and briefingAudio.mp3 will arrive in the folder

#### Scenario: Script run twice
- **WHEN** `delegate_analysis.py` is run again for the same project
- **THEN** no duplicate card is created
