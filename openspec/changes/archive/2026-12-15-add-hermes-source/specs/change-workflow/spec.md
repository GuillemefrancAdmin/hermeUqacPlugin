## MODIFIED Requirements

### Requirement: Taking upstream updates
New versions of customised plugins SHALL be taken with `git subtree pull --prefix=plugins/<name> <author repo> <branch>`, and new Hermes releases with `git subtree pull --prefix=hermes-agent https://github.com/NousResearch/hermes-agent.git <tag>`. Conflicts SHALL be resolved keeping both the author's fixes and the local behaviour, then deployed and verified like any change. Pinned versions in `pack/*.yaml` SHALL be updated only deliberately, with exact 40-character commit ids.

#### Scenario: Conflict on update
- **WHEN** the author and the local change both edited the same function
- **THEN** the merge keeps both behaviours and the specs are checked against the result

#### Scenario: Hermes app updated on this PC
- **WHEN** the installed Hermes moves to a new release tag
- **THEN** `hermes-agent/` is updated to that tag with `git subtree pull`, keeping every `local patch` edit
