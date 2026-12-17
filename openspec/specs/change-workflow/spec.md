# change-workflow Specification

## Purpose
The order of work for any change in hermeUqacPlugin, so every change has a recorded reason (OpenSpec), a recorded diff (git), a deployment, and a check. Written for coding agents (Claude Code, Copilot, Cline, OpenCode) and people working in this repository.

## Requirements

### Requirement: Spec first for behaviour changes
A change to behaviour SHALL start with an OpenSpec change (`/openspec-propose "<idea>"`, or `openspec new change <name>`) holding the proposal, the spec deltas and the tasks, before code is written. Typos, comments and refactors with no behaviour change MAY skip it. When the change is done, it SHALL be archived (`/openspec-archive`), which updates `openspec/specs`.

#### Scenario: New feature request
- **WHEN** the user asks for a new right-click action on project cards
- **THEN** a change proposal with a delta to `projects-hub-workspace` is written first, then implemented, then archived

### Requirement: Specs describe reality
`openspec/specs` SHALL describe what the installed setup does now. A coding agent that finds a difference between a spec and the code or behaviour SHALL report it and fix one or the other in the same change, not leave them out of step. Unverified behaviour SHALL be written as an open question, not as a requirement.

#### Scenario: Setting not behaving as specified
- **WHEN** observed behaviour contradicts a requirement
- **THEN** the spec gets an « Open question » note or a corrected requirement

### Requirement: Order of work
Each change SHALL go through: read the relevant specs and Hermes source; edit files in this repository only; check syntax (`node --check` for JS, Python `ast.parse`, PowerShell parser); deploy as `hermes-deployment` says; verify in Hermes (logs, CLI, or the user's test when sign-in is needed); commit; push.

#### Scenario: Plugin route edited
- **WHEN** `plugin_api.py` was edited
- **THEN** the agent checks its syntax, restarts the gateway safely, confirms the routes mounted, and only then commits and reports

### Requirement: Commits
Commits SHALL be small and describe what changed and why. Commits made by an AI agent SHALL end with its `Co-Authored-By` line. Only the files of the change SHALL be committed (`git add <paths>`): edits by someone else in the working tree SHALL be left as they are and reported, never committed, reverted or overwritten without the user's agreement.

#### Scenario: Unknown edits in the working tree
- **WHEN** `git status` shows modified files the agent did not touch
- **THEN** the agent commits only its own files and tells the user about the others

### Requirement: Check before pushing
Before every push, tracked files SHALL be scanned for secrets (keys, tokens, password hashes, personal email, private host names or addresses). Pushing SHALL go only to this repository's own remote. A new remote repository, fork or visibility change SHALL be made only with the user's agreement.

#### Scenario: Secret found
- **WHEN** the scan finds a key in a tracked file
- **THEN** the file is fixed and the commit amended before anything is pushed

### Requirement: Taking upstream updates
New versions of customised plugins SHALL be taken with `git subtree pull --prefix=plugins/<name> <author repo> <branch>`. New Hermes releases SHALL NOT be brought into this repository; the workspace's read-only Hermes source folder is pointed at the new version folder instead. Conflicts SHALL be resolved keeping both the author's fixes and the local behaviour, then deployed and verified. Pinned versions in `pack/*.yaml` SHALL be updated only deliberately, with exact 40-character commit ids.

#### Scenario: Conflict on update
- **WHEN** the author and the local change both edited the same function
- **THEN** the merge keeps both behaviours and the specs are checked against the result

#### Scenario: Hermes app updated on this PC
- **WHEN** the installed Hermes moves to a new release tag
- **THEN** the workspace's read-only Hermes source folder is pointed at the new version folder, and no Hermes source is added to this repository
