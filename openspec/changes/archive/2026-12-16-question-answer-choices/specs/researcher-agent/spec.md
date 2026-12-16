## ADDED Requirements

### Requirement: Questions with answer choices
Every question the researcher asks the user (card comment, card result, `ANALYSIS.md` questions section) SHALL come with 2 to 4 numbered answer choices, the recommended one first and marked « (recommandé) », ending with « Autre : précisez ». When the `clarify` tool is available, the researcher SHALL use it instead. It SHALL NOT ask an open question without choices.

#### Scenario: Researcher blocked
- **WHEN** the researcher needs the user to choose between two sources of scope
- **THEN** its card comment lists the question with numbered choices, then it blocks the card
