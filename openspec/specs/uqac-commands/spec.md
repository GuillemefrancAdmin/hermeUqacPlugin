# uqac-commands Specification

## Purpose
Give the user one entry point, `/uqac`, for everything the UQAC plugin does: install the UQAC agents and plugins, start a UQAC project, and report what is installed. The same actions are available in a terminal as `hermes uqac`.

## Requirements

### Requirement: Single chat command
The plugin SHALL register one chat command, `/uqac`, with the subcommands `init`, `update`, `newProject`, `status` and `help`. It SHALL NOT register any other chat command, such as a separate setup command.

#### Scenario: Unknown or missing subcommand
- **WHEN** the user types `/uqac` with no subcommand, with `help`, or with an unknown word
- **THEN** the command replies with the usage text that lists `init`, `init text`, `init yes`, `init no`, `update`, `newProject`, `status` and `help`

### Requirement: Local chats only
`/uqac` SHALL run only in chats on this computer: Hermes Desktop, the CLI or the TUI. Messaging platforms are excluded because `/uqac init` installs software on the machine.

#### Scenario: Command from a messaging platform
- **WHEN** `/uqac` arrives from a messaging platform
- **THEN** the command refuses with "/uqac only works in a chat on this computer (Hermes Desktop, CLI or TUI)." and changes nothing

### Requirement: Terminal command
The plugin SHALL register the terminal command `hermes uqac` with the subcommands `init`, `update` and `status`. Progress SHALL print line by line in the terminal.

#### Scenario: Interactive terminal init
- **WHEN** the user runs `hermes uqac init` in an interactive terminal
- **THEN** the command asks a y/N question for each pending item and installs only the items answered yes

### Requirement: Plugin update
`/uqac update` and `hermes uqac update` SHALL update this plugin from its GitHub repository in every agent that has it. For each such agent, the command SHALL check with `hermes -p <agent> plugins check-updates --json`. It SHALL run `hermes -p <agent> plugins update uqac-project-management` only when that check reports an update. It SHALL NOT change any agent, chat or setting, nor pass `--force` or `--yes` (Hermes refuses `--yes` with a plugin name). In a chat, the command SHALL start an agent reply that calls `uqac_setup` with `{"action": "update"}`, so the update is not cut off by the command time limit. When anything was updated, the reply SHALL tell the user to restart Hermes Desktop, then type `/uqac init` to update the bundled agents.

#### Scenario: A new commit on GitHub
- **WHEN** the user types `/uqac update` and the repository has a newer commit than an agent's copy of the plugin
- **THEN** that agent's copy is updated, the reply shows the old and new commits, and it asks for a restart followed by `/uqac init`

#### Scenario: Already up to date
- **WHEN** every agent's copy matches the repository
- **THEN** nothing is updated and each agent is reported as up to date

### Requirement: Status report
`/uqac status` and `hermes uqac status` SHALL list:
- each bundled agent, with its installed version and the version available;
- each required plugin, with its state in every existing Hermes agent: enabled, disabled or missing.

#### Scenario: Status after a complete setup
- **WHEN** every bundled agent is installed and every required plugin is enabled in every agent
- **THEN** the status shows every item as done, and `/uqac init` would have nothing to ask
