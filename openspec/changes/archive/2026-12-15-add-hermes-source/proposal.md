## Why

The owner wants to be able to build the Hermes desktop app from this repository, and to change Hermes itself when a plugin cannot do the job (for example, opening a card in the Kanban page's own task window from another page). Until now the repository held only customisations and forbade copying the Hermes source in.

## What Changes

- Add the Hermes Agent source (NousResearch/hermes-agent) as `hermes-agent/` with `git subtree add`, full upstream history, pinned to tag `v1.0.2` (the version installed on this PC).
- **BREAKING (for the layout rules)**: the requirement « Hermes's own code is read-only reference » no longer forbids a copy of the source in this repository. The *installed* Hermes stays read-only; the copy in `hermes-agent/` may be edited and built.
- Upstream updates of `hermes-agent/` are taken with `git subtree pull`, like customised plugins.
- Plugins, skills, profiles and settings stay the preferred way to change behaviour; editing `hermes-agent/` is for changes a plugin cannot make.
- Docs (`README.md`, `AGENTS.md`, `openspec/config.yaml` context) updated to match.

Out of scope: building the app, publishing or installing a self-built Hermes, and any edit to the Hermes source itself.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `repository-layout`: the source copy is allowed in `hermes-agent/`, the installed Hermes stays read-only, and the layout table gains `hermes-agent/`.
- `change-workflow`: upstream Hermes updates are taken with `git subtree pull --prefix=hermes-agent`.

## Impact

- Repository size grows by about 1.8 GB (upstream history); the first push is large.
- The secret scan before each push covers this repository's own files; the upstream source is public and is not rescanned file by file.
- The installed Hermes, its links to this repository and the deploy script are unchanged.
