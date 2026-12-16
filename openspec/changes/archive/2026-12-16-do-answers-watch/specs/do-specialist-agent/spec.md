## ADDED Requirements

### Requirement: Answers watch
A scheduled job of the `specialistedo` profile SHALL check every 30 minutes, with the monitor script `surveillerReponses.py` and without a model call, whether a DO/DA project has all questions of its latest collection questions file answered, with answers newer than its latest draft. Only then SHALL the agent run, integrate the answers into the next DO/DA version (skill steps 4 to 6, unattended), and put any new question in the next questions file.

#### Scenario: Last question answered
- **WHEN** the owner saves the last of the 26 answers of the Ventoux questions in the Questions tab
- **THEN** within 30 minutes the specialist writes the next DO version, checklist and register entries from those answers, without asking anything

#### Scenario: Answers incomplete
- **WHEN** 20 of 26 questions are answered
- **THEN** the script prints nothing and no agent runs
