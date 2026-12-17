# Tasks

## 1. Commit the hermes-agent source removal

- [x] 1.1 Confirm the working tree shows only `D` entries for `hermes-agent/` (no other modified files) via `git status --short`.
- [ ] 1.2 Stage the `hermes-agent/` deletions with `git add -A`; verify the deletions are staged.
- [ ] 1.3 Commit the staged deletions with a message naming the removal and the tag `v1.0.5`; verify `git status --short` shows no remaining `D` entries for `hermes-agent/`.

## 2. Delete untracked junk files

- [ ] 2.1 Remove `plugins/projects-hub/dashboard/__pycache__/`; verify the folder is gone.
- [ ] 2.2 Remove `plugins/uqac-project-management/__pycache__/`; verify the folder is gone.
- [ ] 2.3 Remove `plugins/projects-hub/.hermes-catalog.json`; verify the file is gone.
- [ ] 2.4 Remove `.github/copilot-instructions.md` and `.github/copilot-toolbox-*.md`; verify they are gone and `.gitignore` still blocks them.

## 3. Update AGENTS.md

- [ ] 3.1 Edit the project description (line 7) to drop the `hermes-agent/` source-copy reference; verify no stale mention remains.
- [ ] 3.2 Edit rule 2 (line 44) to drop the `hermes-agent/` edit/local-patch reference; verify.
- [ ] 3.3 Edit the useful-commands block (line 68) to drop the `git subtree pull --prefix=hermes-agent` line; verify.
- [ ] 3.4 Edit the logs/hermes-source line (line 71) to drop the `hermes-agent/` reference; verify.

## 4. Update README.md

- [ ] 4.1 Edit the folder table (line 19) to drop the `hermes-agent/` row; verify.
- [ ] 4.2 Edit the rules (lines 25-26) to drop the `hermes-agent/` edit and subtree-pull references; verify.
- [ ] 4.3 Edit the "Build my own Hermes desktop app" section (lines 29-38) to drop the section (the build script is removed); verify.

## 5. Update the repository-layout main spec

- [ ] 5.1 Drop the `hermes-agent/` row from the Repository layout reference table; verify.
- [ ] 5.2 Update the `scripts/` row to note Build-HermesDesktop.ps1 is removed; verify.
- [ ] 5.3 Run `openspec validate --specs --strict`; verify it passes.

## 6. Remove the build script

- [ ] 6.1 Remove `scripts/Build-HermesDesktop.ps1`; verify the file is gone.
- [ ] 6.2 Verify no other script references `Build-HermesDesktop.ps1`; verify.

## Workflow follow-up

- Archive the change after the project's review requirements are satisfied.
- Verify the archived result.