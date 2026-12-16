## ADDED Requirements

### Requirement: Modified bundled skills deployed whole
For a skill shipped with Hermes and modified in this repository (`grounded-citations`), the deploy SHALL copy every file of `skills/<name>/` into each profile's copy, not only `SKILL.md`, because Hermes never updates a user-modified skill folder. The replaced files SHALL be backed up first. When Hermes ships a new version of the skill, `skills/<name>/` SHALL be updated with a stock commit, then the local change reapplied in a second commit.

#### Scenario: New scripts in a Hermes release
- **WHEN** the Hermes release adds scripts to the skill and the repository copy is updated
- **THEN** the next deploy puts those scripts in the default and researcher profiles, and `hermes skills list-modified` still lists the skill
