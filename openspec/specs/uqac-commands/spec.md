# uqac-commands Specification

## Purpose
Give the user one entry point, `/uqac`, for everything the UQAC plugin does: install the UQAC agents and plugins, start a project Cadrage, and report what is installed. The same actions are available in a terminal as `hermes uqac`.

## Requirements

### Requirement: Single chat command
The plugin SHALL register one chat command, `/uqac`, with the subcommands `init`, `cadrage [projet]`, `status` and `help`. It SHALL NOT register any other chat command, such as a separate setup command.

#### Scenario: Unknown or missing subcommand
- **WHEN** the user types `/uqac` with no subcommand, with `help`, or with an unknown word
- **THEN** the command replies with the usage text that lists `init`, `init text`, `init yes`, `init no`, `cadrage [projet]`, `status` and `help`

### Requirement: Local chats only
`/uqac` SHALL run only in chats on this computer: Hermes Desktop, the CLI or the TUI. Messaging platforms are excluded because `/uqac init` installs software on the machine.

#### Scenario: Command from a messaging platform
- **WHEN** `/uqac` arrives from a messaging platform
- **THEN** the command refuses with "/uqac only works in a chat on this computer (Hermes Desktop, CLI or TUI)." and changes nothing

### Requirement: Terminal command
The plugin SHALL register the terminal command `hermes uqac` with the subcommands `init` and `status`. Progress SHALL print line by line in the terminal.

#### Scenario: Interactive terminal init
- **WHEN** the user runs `hermes uqac init` in an interactive terminal
- **THEN** the command asks a y/N question for each pending item and installs only the items answered yes

#### Scenario: Cadrage from a terminal
- **WHEN** a cadrage is requested where no chat can receive a message
- **THEN** the command answers that `/uqac cadrage` works in a chat with a UQAC agent, not in a terminal

### Requirement: Status report
`/uqac status` and `hermes uqac status` SHALL list:
- each bundled agent, with its installed version and the version available;
- each required plugin, with its state in every existing Hermes agent: enabled, disabled or missing.

#### Scenario: Status after a complete setup
- **WHEN** every bundled agent is installed and every required plugin is enabled in every agent
- **THEN** the status shows every item as done, and `/uqac init` would have nothing to ask
