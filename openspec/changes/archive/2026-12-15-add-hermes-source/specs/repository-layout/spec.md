## MODIFIED Requirements

### Requirement: One repository for all customisations
All customisations of Hermes Agent SHALL live in this one git repository (on this PC `D:\Github\hermesCustom`, remote `GuillemefrancAdmin/hermesCustom`, private, branch `main`), with the folders listed in « Repository layout » (Reference).

New kinds of customisation SHALL get a folder following this pattern, and this spec SHALL be updated in the same change.

#### Scenario: Adding a second customised plugin
- **WHEN** a coding agent needs to change the SourceBook plugin
- **THEN** it brings SourceBook in as `plugins/sourcebook` with `git subtree add`, links it, removes it from `pack/hermes-pack.yaml`, and does not edit the copy under the Hermes home

#### Scenario: Looking for the Hermes source
- **WHEN** a coding agent needs to read or change Hermes's own code
- **THEN** it uses `hermes-agent/` in this repository, a git subtree of NousResearch/hermes-agent

### Requirement: Hermes's own code is read-only reference
The installed Hermes (under `C:\Program Files\WindowsApps\…` and the copies under `%LOCALAPPDATA%\hermes`) SHALL only be read, never edited. The Hermes source copy in `hermes-agent/` MAY be edited and built, but only for changes a plugin, skill, profile or setting cannot make; each such edit SHALL be marked with a `local patch <yyyy-MM-dd>` comment.

#### Scenario: Need to change Hermes behaviour
- **WHEN** a feature requires behaviour Hermes does not have
- **THEN** it is implemented in a plugin, skill, profile or setting in this repository if that is possible, and only otherwise in `hermes-agent/`, with a `local patch` comment

#### Scenario: Editing the installed Hermes
- **WHEN** a fix seems to need a change under `%LOCALAPPDATA%\hermes\hermes-agent` or `C:\Program Files\WindowsApps`
- **THEN** the change is made in `hermes-agent/` of this repository instead, and the installed files stay untouched

## ADDED Requirements

### Requirement: Hermes source pinned to the installed version
`hermes-agent/` SHALL hold NousResearch/hermes-agent with its full upstream history, at the release tag installed on this PC (first added at `v1.0.2`). The tag it is at SHALL be named in the commit that adds or updates it.

#### Scenario: Checking which Hermes version the copy is
- **WHEN** someone needs the version of `hermes-agent/`
- **THEN** the latest commit message touching `hermes-agent/` names the upstream tag it was taken from

