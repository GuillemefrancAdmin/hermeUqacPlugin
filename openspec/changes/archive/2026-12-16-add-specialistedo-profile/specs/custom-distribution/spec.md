## ADDED Requirements

### Requirement: Specialist profile installed
The installer SHALL install the `specialistedo` profile from `profiles/specialistedo` when it does not exist, link `redaction-do-da` and `project-kickoff` into it, link its `plugin-data\sourcebook\notebooks` folder to the default profile's notebooks folder when absent, and seed its bundled skills. The deploy SHALL copy `profiles/specialistedo/SOUL.md` into the profile.

#### Scenario: Install on a new PC
- **WHEN** the installer runs on a PC without the `specialistedo` profile
- **THEN** the profile exists afterwards with the linked skill, SourceBook access to the default notebooks, and the repository's SOUL.md
