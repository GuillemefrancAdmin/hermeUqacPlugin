# hermes-reset Specification

## Purpose
Give developers one command, `scripts/reset-hermes.ps1`, that returns the local Hermes Desktop install to a fresh state while keeping the model setup, so `/uqac init` can be tested from scratch the way a new user meets it.

## Requirements

### Requirement: Repository files only
The reset SHALL use only files from this repository, the Hermes CLI, the Hermes Desktop app and standard Windows tools. It SHALL need no Node install and no file outside the repository.

#### Scenario: Run on a machine without Node
- **WHEN** a developer runs `powershell -ExecutionPolicy Bypass -File scripts\reset-hermes.ps1` on a machine without Node
- **THEN** the reset completes, running `desktop_panes/clear-panes.cjs` with the Hermes Desktop executable as Node

### Requirement: Keep the model setup
The reset SHALL keep the top-level `model:` and `providers:` blocks of `config.yaml`, and the `.env` lines whose key is named by a `key_env` in those blocks. It SHALL read them from the current config instead of assuming a provider. It SHALL keep nothing else, and it SHALL never print a key's value.

#### Scenario: LiteLLM setup
- **WHEN** the config uses the `litellm` provider with `key_env: LITELLM_API_KEY`
- **THEN** after the reset, `config.yaml` holds the same `model:` and `providers:` blocks, `.env` holds only `LITELLM_API_KEY` with its value, and the output names the key without its value

### Requirement: Back up before removing
Before removing anything, the reset SHALL close Hermes Desktop. It SHALL then copy the chats (`state.db` files of the default agent and of each profile) and the app storage to a backup folder, which defaults to `%TEMP%\hermes-reset-<date-time>` and can be set with `-BackupDir`.

#### Scenario: Chosen backup folder
- **WHEN** the developer passes `-BackupDir D:\backup`
- **THEN** the chats and the app storage are copied there, and the output names that folder

### Requirement: Fresh state
The reset SHALL:
- delete every profile;
- stop the gateway;
- run `hermes uninstall --data --yes`;
- remove the folders the uninstall leaves behind: backups, plugins, profiles, desktop-plugins, plugin-data, skills, sessions, memories, cron and kanban.

#### Scenario: After the reset
- **WHEN** the reset completes
- **THEN** only the default agent exists, no UQAC plugin or agent is installed, and the output says to install the UQAC plugin from Hermes Market, restart the app and type `/uqac init`

### Requirement: Forget the plugin pane choices
The reset SHALL delete the app's saved plugin pane choices (localStorage key `hermes.desktop.pluginDecisions.v2`), so every package pane is off again, as for a new user, and the restart step of `/uqac init` can be tested.

#### Scenario: Panes off after the reset
- **WHEN** the reset completes after the panes had been turned on
- **THEN** `/uqac init` sees the panes as off and offers the restart once the installs are done
