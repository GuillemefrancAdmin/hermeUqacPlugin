# do-specialist-agent Specification

## Purpose
The DO/DA specialist agent: the `specialistedo` Hermes profile and its `redaction-do-da` skill, which write and check the opportunity and business cases (DO/DA) of Québec RI projects. Written for coding agents and people changing the specialist.

## Requirements

### Requirement: Specialist profile from the repository
The `specialistedo` profile SHALL be defined in `profiles/specialistedo/` (SOUL.md, role-only config.yaml, distribution.yaml) and SHALL NOT carry a model, keys or user settings. Its skill `redaction-do-da` SHALL live in `skills/redaction-do-da/` and be linked into the profile (`skills\productivity\redaction-do-da`).

#### Scenario: Skill edited
- **WHEN** someone changes the DO skill
- **THEN** they edit `skills/redaction-do-da/` in hermeUqacPlugin, and the profile uses the change without a deploy

### Requirement: Knowledge base outside the repository
The skill's knowledge base (templates, `baseConnaissance/`, EFVP method) SHALL stay in the `agentSpecialisteDo` project folder and SHALL NOT be committed to hermeUqacPlugin. The installer SHALL warn when that folder is missing.

#### Scenario: New PC without the project folder
- **WHEN** the installer runs on a PC without `<ProjectsRoot>\agentSpecialisteDo`
- **THEN** it installs the profile and prints a warning that the knowledge base must be copied there

### Requirement: Specialist asks with choices and writes French
The specialist's SOUL.md SHALL require formal French, cited sources, the `[non vérifié]` and `[à confirmer par l'organisme]` marks, mandatory human review, and questions to the user with 2 to 4 answer choices (recommended first).

#### Scenario: Missing template field
- **WHEN** a DO field has no value in the project documents
- **THEN** the specialist asks the user with `clarify` and 2 to 4 choices, or, running unattended, lists the question with numbered choices in its report

### Requirement: Answers watch
A scheduled job of the `specialistedo` profile SHALL check every 30 minutes, with the monitor script `surveillerReponses.py` and without a model call, whether a DO/DA project has all questions of its latest collection questions file answered, with answers newer than its latest draft. Only then SHALL the agent run, integrate the answers into the next DO/DA version (skill steps 4 to 6, unattended), and put any new question in the next questions file.

#### Scenario: Last question answered
- **WHEN** the owner saves the last of the 26 answers of the Ventoux questions in the Questions tab
- **THEN** within 30 minutes the specialist writes the next DO version, checklist and register entries from those answers, without asking anything

#### Scenario: Answers incomplete
- **WHEN** 20 of 26 questions are answered
- **THEN** the script prints nothing and no agent runs
