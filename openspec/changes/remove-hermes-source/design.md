# Design

## Context

See proposal.md — Why. The repo carries ~31,899 tracked files of the `hermes-agent/` Hermes source subtree (git subtree of NousResearch/hermes-agent at the installed tag). The working tree already deleted them but left them uncommitted. Untracked junk (`__pycache__/`, `.hermes-catalog.json`, `copilot-*.md`) sits on disk and is already gitignored, so it is not tracked. `scripts/Build-HermesDesktop.ps1` depends on `hermes-agent/` (its `-Sync` runs `git subtree split --prefix=hermes-agent`), so it can no longer build once the source is gone.

## Goals / Non-Goals

**Goals:**
- Remove `hermes-agent/` from the repository (commit the working-tree deletions).
- Delete the untracked junk files from disk.
- Update `repository-layout` and `change-workflow` specs (via deltas, merged at archive) and the repository docs (`AGENTS.md`, `README.md`) to drop `hermes-agent/` references.
- Remove `scripts/Build-HermesDesktop.ps1` (dead without the source).

**Non-Goals:**
- Do not strip skills, profiles, settings, scripts (other than the build script), pack, plugins or openspec — those stay, they are what Hermes runs.
- Do not change plugin behaviour or deployment steps.

## Decisions

- **Commit the deletions via `git add -A`**: the files are already deleted from the working tree; `git add -A` stages the deletions (and respects `.gitignore` for untracked junk, so junk is not added). Then `git commit` with a clear message. Alternative considered: `git rm -r` — rejected, the files are already gone from disk, `git add` records the deletion.
- **Junk deletion by `Remove-Item`**: the junk is untracked and gitignored, so deleting from disk needs no git commit. Alternative considered: `git rm --cached` — rejected, they are not tracked.
- **Remove `Build-HermesDesktop.ps1`**: the script's `-Sync` step runs `git subtree split --prefix=hermes-agent` from this repo; with the source gone it can no longer build. Alternative considered: keep it marked obsolete — rejected, it is dead code. The workspace's read-only Hermes source folder still provides the source for reading.
- **Spec updates via deltas**: `repository-layout` and `change-workflow` deltas are written in the change folder; at archive they merge into the main specs. The `repository-layout` Reference tables (which reference `hermes-agent/`) are edited directly in the main spec during apply, since Reference tables are not requirement-level deltas.

## Risks / Trade-offs

- [Large commit of ~31,899 deletions] → Mitigation: stage with `git add -A`, commit with a single clear message naming the removal and the tag it was at.
- [Hermes source subtree history leaves the repo] → Mitigation: git history still holds the commits that added it; the upstream source is reachable through the workspace's read-only folder.
- [Build script removal loses the custom desktop build capability] → Mitigation: README notes the script is removed; the workspace folder still provides read-only source for searching.

## Migration Plan

1. Commit the `hermes-agent/` deletions (`git add -A` + commit).
2. Delete junk from disk (`Remove-Item`).
3. Update docs (`AGENTS.md`, `README.md`).
4. Edit `openspec/specs/repository-layout/spec.md` Reference tables.
5. Remove `scripts/Build-HermesDesktop.ps1`.
6. Validate specs (`openspec validate --specs --strict`).
7. Archive the change (`openspec archive`).

## Open Questions

(none — the build-script removal is resolved: the script is dead without the source.)