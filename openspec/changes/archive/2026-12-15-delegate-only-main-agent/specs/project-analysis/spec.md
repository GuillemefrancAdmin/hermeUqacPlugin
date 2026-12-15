## MODIFIED Requirements

### Requirement: Runs in the background, once
The analysis SHALL run as the « Analyse approfondie » card's worker, never in a chat, even when the user asks « fais l'analyse ici ». If `ANALYSIS.md` already exists it SHALL NOT be redone unless the user deletes it or asks « refais l'analyse ».

#### Scenario: Analysis exists
- **WHEN** a worker starts and `ANALYSIS.md` exists in the folder
- **THEN** it summarises the file in 5 lines and asks what to do next instead of researching

#### Scenario: User asks for the analysis in the chat
- **WHEN** the user says « fais l'analyse ici »
- **THEN** the chat agent checks the board and creates or points to the « Analyse approfondie » card instead of researching
