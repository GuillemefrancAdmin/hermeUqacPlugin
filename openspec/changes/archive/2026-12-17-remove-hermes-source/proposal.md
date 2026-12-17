# Proposal

## Why

The repository carries ~31,899 tracked files of the Hermes source subtree (`hermes-agent/`), which bloats the repo and is not needed for the plugin. The working tree already deleted them but left them uncommitted. Removing the subtree and the junk files the spec forbids (`__pycache__/`, `.hermes-catalog.json`, `copilot-*.md`) keeps the repo focused on the customisations Hermes actually runs (plugins, skills, profiles, settings) and matches the repository-layout spec.

## What Changes

- Remove `hermes-agent/` (the NousResearch/hermes-agent git subtree) from the repository: commit the ~31,899 working-tree deletions.
- Delete untracked junk the spec forbids: `__pycache__/` folders in both plugins, `plugins/projects-hub/.hermes-catalog.json`, `.github/copilot-instructions.md`, `.github/copilot-toolbox-*.md`.
- **BREAKING (for the layout rules)**: `repository-layout` no longer holds a copy of the Hermes source; the installed Hermes stays read-only and is reached through the workspace's read-only folder, not the repo. Behaviour changes go only through plugins, skills, profiles and settings.
- Update `repository-layout` and `change-workflow` specs to drop the `hermes-agent/` references: upstream Hermes releases are taken into the workspace folder, not into the repo; the "Hermes source pinned to the installed version" requirement is removed.

## Capabilities

### New Capabilities
(none)

### Modified Capabilities
- `repository-layout`: the layout no longer includes `hermes-agent/`; the "Hermes source pinned to the installed version" requirement is removed; "Hermes's own code is read-only reference" is changed (no source copy in the repo; behaviour changes go only through plugins/skills/profiles/settings); the reference tables drop the `hermes-agent/` row.
- `change-workflow`: the "Taking upstream updates" requirement drops the `hermes-agent/` subtree pull (new Hermes releases go to the workspace folder); the "Hermes app updated on this PC" scenario is changed to point at the workspace folder instead of the repo.

## Impact

- Git: ~31,899 deletions of `hermes-agent/` committed; untracked junk deleted from disk.
- Specs: `repository-layout` and `change-workflow` deltas.
- Scripts: `scripts/Build-HermesDesktop.ps1` depends on `hermes-agent/` (its `-Sync` step runs `git subtree split --prefix=hermes-agent`); with the source gone the script can no longer build — it will be removed (see design).
- Docs: `AGENTS.md`, `README.md` references to `hermes-agent/` will be updated.