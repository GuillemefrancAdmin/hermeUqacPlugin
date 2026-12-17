# Spec Delta

## MODIFIED Requirements

### Requirement: Taking upstream updates

New versions of customised plugins SHALL be taken with `git subtree pull --prefix=plugins/<name> <author repo> <branch>`. New Hermes releases SHALL NOT be brought into this repository: the workspace's read-only Hermes source folder is pointed at the new version folder instead (see `hermes-deployment`). Conflicts SHALL be resolved keeping both the author's fixes and the local behaviour, then deployed and verified like any change. Pinned versions in `pack/*.yaml` SHALL be updated only deliberately, with exact 40-character commit ids.

#### Scenario: Conflict on update

- **WHEN** the author and the local change both edited the same function
- **THEN** the merge keeps both behaviours and the specs are checked against the result

#### Scenario: Hermes app updated on this PC

- **WHEN** the installed Hermes moves to a new release tag
- **THEN** the workspace's read-only Hermes source folder is pointed at the new version folder, and no Hermes source is added to this repository