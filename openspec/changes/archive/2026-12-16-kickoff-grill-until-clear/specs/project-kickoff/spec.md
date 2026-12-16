## MODIFIED Requirements

### Requirement: Cadrage with grill-me
The Cadrage SHALL load the official `grill-me` skill (load name `software-development/grill-me`, because `nox-grill-me` declares the same name) and SHALL ask rounds of at most 5 numbered questions, each with a recommended answer, in French, about the user's intent only, without other tool calls. There SHALL be no limit on the number of rounds: the agent SHALL keep asking until the goal, scope in and out, audience, constraints, deadline, expected deliverable and existing sources each have a clear answer (no answer, a vague answer or a contradiction means not clear). « vas-y » SHALL adopt the remaining recommendations. The Cadrage SHALL end with a synthesis and part A SHALL start once the user confirms.

#### Scenario: First round
- **WHEN** the Cadrage starts
- **THEN** the agent asks at most 5 questions with recommendations and ends its turn

#### Scenario: Vague answer
- **WHEN** the user answers « on verra » about the deadline after the third round
- **THEN** the agent asks a fourth round about the deadline instead of moving to the synthesis

#### Scenario: User accepts the recommendations
- **WHEN** the user answers « vas-y » to a round
- **THEN** the agent adopts the open recommendations, shows the synthesis and starts part A after confirmation, without another round
