# Spec Delta

## MODIFIED Requirements

### Requirement: Plugin folder and link
The plugin SHALL live in `plugins/uqac-project-management/` of this repository (API-only: `plugin.yaml`, `dashboard/manifest.json`, `dashboard/plugin_api.py`, `README.md`), and Hermes SHALL reach it through a folder link from its home (`%LOCALAPPDATA%\hermes\plugins\uqac-project-management`). Hermes's automatic plugin update SHALL NOT change it: it runs from this repository, and new versions are merged with `git subtree pull --prefix=plugins/uqac-project-management https://github.com/GuillemefrancAdmin/hermeUqacPlugin.git main`. The plugin folder SHALL stay as-is in `hermeUQacPlugin` (not converted into a `git subtree add`-sourced folder). Open question: the URL given (`https://github.com/GuillemefrancAdmin/hermeUqacPlugin.git`) is the same repository the plugin already lives in (`GuillemefrancAdmin/hermeUqacPlugin`), so the pull is circular unless the plugin source is split into a separate author repository.

#### Scenario: Editing the plugin API
- **WHEN** someone changes `dashboard/plugin_api.py` in this repository
- **THEN** the running Hermes uses the change after a gateway restart, with no copy step

#### Scenario: Update path recorded
- **WHEN** the update path for `plugins/uqac-project-management` is recorded
- **THEN** the recorded command is `git subtree pull --prefix=plugins/uqac-project-management https://github.com/GuillemefrancAdmin/hermeUqacPlugin.git main`, the plugin folder stays as-is in `hermeUQacPlugin`, and the circularity is flagged as an open question