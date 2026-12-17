# Spec Delta

## MODIFIED Requirements

### Requirement: One repository for all customisations

All customisations of Hermes Agent SHALL live in this one git repository (on this PC `D:\Github\hermesUQacPlugin`, remote `GuillemefrancAdmin/hermesCustom`, private, branch `main`), with the folders listed in « Repository layout » (Reference).
New kinds of customisation SHALL get a folder following this pattern, and this spec SHALL be updated in the same change.

#### Scenario: Adding a second customised plugin

- **WHEN** a coding agent needs to change the SourceBook plugin
- **THEN** it brings SourceBook in as `plugins/sourcebook` with `git subtree add`, links it, removes it from `pack/hermes-pack.yaml`, and does not edit the copy under the Hermes home

#### Scenario: Looking for the Hermes source

- **WHEN** a coding agent needs to read Hermes's own code
- **THEN** it uses the workspace's read-only Hermes source folder (the second folder of `hermeUqacPlugin.code-workspace`), not this repository; behaviour changes go only through plugins, skills, profiles and settings

### Requirement: Hermes's own code is read-only reference

The installed Hermes (under `C:\Program Files\WindowsApps\…` and the copies under `%LOCALAPPDATA%\hermes`) SHALL only be read, never edited. This repository SHALL NOT hold a copy of the Hermes source. Behaviour changes SHALL be made only in plugins, skills, profiles or settings in this repository; when those cannot make the change, the installed Hermes stays read-only and the change is reported as not possible here.

#### Scenario: Need to change Hermes behaviour

- **WHEN** a feature requires behaviour Hermes does not have
- **THEN** it is implemented in a plugin, skill, profile or setting in this repository, and the installed Hermes stays untouched

#### Scenario: Editing the installed Hermes

- **WHEN** a fix seems to need a change under `%LOCALAPPDATA%\hermes\hermes-agent` or `C:\Program Files\WindowsApps`
- **THEN** the change is made in a plugin, skill, profile or setting of this repository instead, and the installed files stay untouched

## REMOVED Requirements

### Requirement: Hermes source pinned to the installed version

`hermes-agent/` SHALL hold NousResearch/hermes-agent with its full upstream history, at the release tag installed on this PC (first added at `v1.0.2`). The tag it is at SHALL be named in the commit that adds or updates it.

**Reason**: The Hermes source subtree is no longer kept in this repository; the repo holds only the customisations Hermes runs, not the upstream source.
**Migration**: The installed Hermes version is checked through the workspace's read-only Hermes source folder and the `hermes` CLI, not through a repo copy; no `git subtree pull` of Hermes source is run in this repo.