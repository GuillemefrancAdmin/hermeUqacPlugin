# Design

## Context

See proposal.md - Why. The `plugins/uqac-project-management` plugin already lives in this repository (`GuillemefrancAdmin/hermeUqacPlugin`) and is linked into Hermes through a folder link. The existing `uqac-project-management` requirement "Plugin folder and link" states that new versions are merged only with `git subtree pull` when an author repository exists. The user wants the update path documented with a specific repo URL and branch (`https://github.com/GuillemefrancAdmin/hermeUqacPlugin.git`, `main`).

## Goals / Non-Goals

**Goals:**
- Document the update path for `plugins/uqac-project-management`: the pull command `git subtree pull --prefix=plugins/uqac-project-management https://github.com/GuillemefrancAdmin/hermeUqacPlugin.git main`, with branch `main`.
- Keep the plugin folder in `hermeUQacPlugin` as-is (API-only source), not converted into a `git subtree add`-sourced folder.
- Refine the existing requirement to record the specific update path rather than the generic "when an author repository exists" wording.

**Non-Goals:**
- No code changes to `plugins/uqac-project-management/`.
- No new remote repository added.
- No conversion of the plugin folder into a git-sourced subtree.
- No requirement change to `custom-distribution` or `change-workflow` (already generic).

## Decisions

**Refine, not add.** The `uqac-project-management` spec already has the "Plugin folder and link" requirement covering the generic pull path. Refine it to record the specific repo URL and branch rather than adding a new requirement, so the update path is concrete without duplicating the existing behavior.

**Flag the circularity.** The URL given (`https://github.com/GuillemefrancAdmin/hermeUqacPlugin.git`) is this same repository the plugin already lives in. `git subtree pull` from it would be circular unless the plugin source is split into a separate author repo. Record this as an open question rather than a requirement — a real separate author repo would resolve it.

## Risks / Trade-offs

- [Circular pull] The given URL is this same repository, so `git subtree pull --prefix=plugins/uqac-project-management` would pull from the repo the plugin already lives in. → Mitigation: flag as an open question; a separate author repo would resolve it.
- [Stale spec wording] The generic "when an author repository exists" wording leaves ambiguity about which repo. → Mitigation: refine to the specific repo URL and branch.

## Open Questions

- Is `https://github.com/GuillemefrancAdmin/hermeUqacPlugin.git` a separate author repository for the plugin, or this same repository? (The URL given matches the repository the plugin already lives in, so the pull would be circular unless the plugin source is split into a separate author repo.) This is a genuinely deferrable unknown that does not change the approach or task breakdown.