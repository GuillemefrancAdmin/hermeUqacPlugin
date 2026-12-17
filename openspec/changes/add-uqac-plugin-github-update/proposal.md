# Proposal

## Why

The `plugins/uqac-project-management` plugin runs from this repository (`hermeUQacPlugin`) and is linked into Hermes through a folder link. Today it has no GitHub author-repo link, so there is no recorded update path for new versions. The user wants a GitHub-based update path documented and configured, so future versions can be pulled into Hermes via `git subtree pull` — but the plugin folder stays as-is in `hermeUQacPlugin` (not converted into a git-sourced subtree).

## What Changes

- Document and configure the update path for `plugins/uqac-project-management`: the pull command `git subtree pull --prefix=plugins/uqac-project-management https://github.com/GuillemefrancAdmin/hermeUqacPlugin.git main`, with branch `main`.
- Keep the plugin folder in `hermeUQacPlugin` as-is (API-only source: `plugin.yaml`, `dashboard/manifest.json`, `dashboard/plugin_api.py`, `README.md`); do **not** convert it into a `git subtree add`-sourced folder.
- Refine the existing `uqac-project-management` requirement "Plugin folder and link" to record the specific update path (repo URL, branch) rather than the generic "when an author repository exists" wording.
- Flag the circularity as an open question: the URL given (`https://github.com/GuillemefrancAdmin/hermeUqacPlugin.git`) is **this same repository** the plugin already lives in, so `git subtree pull` from it would pull from the same repo — circular — unless the plugin source is split into a separate author repo. This is recorded as an open question, not as a requirement.

No code changes. No conversion of the plugin folder. No new remote. Pure documentation/spec refinement.

## Capabilities

### New Capabilities
<!-- None introduced. -->

### Modified Capabilities
- `uqac-project-management`: the "Plugin folder and link" requirement is refined to record the specific update path (repo URL `https://github.com/GuillemefrancAdmin/hermeUqacPlugin.git`, branch `main`) and to flag the circularity as an open question.

`custom-distribution` and `change-workflow` already cover `git subtree pull` generically, so no requirement change is needed there.

## Impact

- Affected: `openspec/specs/uqac-project-management/spec.md` (refined requirement), and the change artifacts (`proposal.md`, spec delta, `design.md`, `tasks.md`).
- No code changes to `plugins/uqac-project-management/`.
- No new remote repository added.
- No conversion of the plugin folder into a git-sourced subtree.