## MODIFIED Requirements

### Requirement: Hermes reads the repository through links
On a machine using this repository, Hermes SHALL reach skills and plugins through Windows junctions, so an edit in the repository is the edit Hermes runs (« Links from the Hermes home » in Reference). Files Hermes cannot read through a link SHALL be copied by `scripts/Deploy-HermesCustom.ps1`: the default profile's and the researcher's `SOUL.md` and the Projects Hub desktop page (`desktop-plugins\projects-hub\plugin.js`, the copy the desktop app loads).

#### Scenario: Editing a skill
- **WHEN** `skills/project-kickoff/SKILL.md` is edited in the repository
- **THEN** the next agent turn in Hermes uses the new text, with no copy step

#### Scenario: Editing the researcher's instructions
- **WHEN** `profiles/researcher/SOUL.md` is edited
- **THEN** it takes effect only after `scripts\Deploy-HermesCustom.ps1` copies it into the profile

#### Scenario: Editing the main agent's instructions
- **WHEN** `profiles/default/SOUL.md` is edited
- **THEN** it takes effect in new chat sessions only after `scripts\Deploy-HermesCustom.ps1` copies it to `%LOCALAPPDATA%\hermes\SOUL.md`
