## MODIFIED Requirements

### Requirement: Cadrage with grill-me
The Cadrage SHALL load the official `grill-me` skill (load name `software-development/grill-me`, because `nox-grill-me` declares the same name) and SHALL ask rounds of at most 5 numbered questions, each with 2 to 4 lettered answer choices (A to D) and a recommended answer (« ➡️ Recommandation : <letter> »), in French, about the user's intent only, without other tool calls. The user MAY answer with the letters or in their own words. « vas-y » SHALL adopt the remaining recommendations. The Cadrage SHALL end with a synthesis and part A SHALL start once the user confirms.

#### Scenario: First round
- **WHEN** the Cadrage starts
- **THEN** the agent asks at most 5 questions, each with lettered choices and a recommendation, and ends its turn

#### Scenario: User answers with letters
- **WHEN** the user answers « 2B, 3A »
- **THEN** the agent takes choice B for question 2 and choice A for question 3

#### Scenario: User accepts the recommendations
- **WHEN** the user answers « vas-y » to a round
- **THEN** the agent adopts the open recommendations, shows the synthesis and starts part A after confirmation, without another round

### Requirement: Project type asked
For a new project, the agent SHALL ask whether it is a UQAC project or a personal project, as the first question of the Cadrage, with the choices « A. Projet UQAC » and « B. Projet personnel » and no recommendation. It SHALL ask it even when the user says « sans questions » (then as the only question), SHALL skip it only when the request already says « UQAC », « personnel » or « perso », and SHALL NOT take « vas-y » as an answer to it. The type (`UQAC` or `Personnel`) SHALL be written in the AGENTS.md header and in the analysis card's Cadrage.

#### Scenario: Request without the type
- **WHEN** the user writes « crée un projet sur X, sans questions »
- **THEN** the agent asks only « projet UQAC ou projet personnel ? » with the choices A and B, and creates the project after the answer

#### Scenario: Request with the type
- **WHEN** the user writes « crée un projet UQAC sur X »
- **THEN** the agent does not ask the type and AGENTS.md shows « Type : UQAC »

## ADDED Requirements

### Requirement: Analysis questions carry answer choices
The « Questions pour l'utilisateur » section of `ANALYSIS.md`, and the questions in the analysis card's result, SHALL give each question 2 to 4 numbered answer choices, the recommended one first and marked « (recommandé) ».

#### Scenario: Analysis written
- **WHEN** the worker writes the questions section of ANALYSIS.md
- **THEN** each question is followed by numbered choices, one marked « (recommandé) »
