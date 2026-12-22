# uqac-commands Specification

## Purpose
Give the user one entry point, `/uqac`, for everything the UQAC plugin does: install the UQAC agents and plugins, start a UQAC project, and report what is installed. The same actions are available in a terminal as `hermes uqac`.

## Requirements

### Requirement: Single chat command
The plugin SHALL register one chat command, `/uqac`, with the subcommands `init`, `update`, `newProject`, `resume`, `recommencer`, `status` and `help`. `/uqac recommencer <phase> <dossier>` (alias `restartPhase`) SHALL restart that phase of the project from zero: the files the agent produced in it and in later phases SHALL move to `<phase folder>/_archive/<yyyymmdd-hhmm>/` (never deleted; `userfileinput/` and the SourceBook notebooks stay), the boards of later phases SHALL be emptied, and the project SHALL be back at that phase with a fresh board; a phase not started yet SHALL be refused. Every reply the user reads SHALL be in French and every error line SHALL say what to do next; the answers of the agent-facing `uqac_project` tool MAY stay in English. `/uqac resume <dossier>` SHALL resume that UQAC project directly (a folder that is not a UQAC project is refused with what to do). French aliases SHALL be accepted: `nouveau` / `nouveauprojet` (newProject), `maj` (update), `etat` / `état` (status), `aide` (help). It SHALL NOT register any other chat command, such as a separate setup command.

#### Scenario: Unknown or missing subcommand
- **WHEN** the user types `/uqac` with no subcommand, with `help`, or with an unknown word
- **THEN** the command replies with the French usage text that lists only `init`, `newProject`, `resume`, `update`, `status` and `help` (the `init` variants still work but are not listed)

### Requirement: Local chats only
`/uqac` SHALL run only in chats on this computer: Hermes Desktop, the CLI or the TUI. Messaging platforms are excluded because `/uqac init` installs software on the machine.

#### Scenario: Command from a messaging platform
- **WHEN** `/uqac` arrives from a messaging platform
- **THEN** the command refuses with "/uqac fonctionne seulement dans une conversation sur cet ordinateur (Hermes Desktop, CLI ou TUI)." and changes nothing

### Requirement: Terminal command
The plugin SHALL register the terminal command `hermes uqac` with the subcommands `init`, `update` and `status`. Progress SHALL print line by line in the terminal.

#### Scenario: Interactive terminal init
- **WHEN** the user runs `hermes uqac init` in an interactive terminal
- **THEN** the command asks a y/N question for each pending item and installs only the items answered yes

### Requirement: Plugin update
`/uqac update` and `hermes uqac update` SHALL update this plugin from its GitHub repository in every agent that has it. For each such agent, the command SHALL check with `hermes -p <agent> plugins check-updates --json`. It SHALL run `hermes -p <agent> plugins update uqac-project-management` only when that check reports an update. It SHALL NOT change any agent, chat or setting, nor pass `--force` or `--yes` (Hermes refuses `--yes` with a plugin name). In a chat, the command SHALL start an agent reply that calls `uqac_setup` with `{"action": "update"}`, so the update is not cut off by the command time limit. It SHALL then update the installed bundled agents in a new process (`hermes -p <agent> uqac update-agents`), so the new plugin code and files are used. When anything was updated, the reply SHALL tell the user to restart Hermes Desktop.

#### Scenario: A new commit on GitHub
- **WHEN** the user types `/uqac update` and the repository has a newer commit than an agent's copy of the plugin
- **THEN** that agent's copy is updated, the reply shows the old and new commits, the bundled agents are updated, and it asks for a restart

#### Scenario: Already up to date
- **WHEN** every agent's copy matches the repository
- **THEN** nothing is updated and each agent is reported as up to date

### Requirement: Automatic agent update
The plugin SHALL register an idle task, `agent-update` (every hour at most, no minimum idle time, first run at once), that updates each installed bundled agent whose version is older than the version shipped in that copy of the plugin, the way `/uqac init` updates it (model, chats and settings kept). It SHALL NOT install an agent that is not installed, nor take an agent back to an older version. Only one agent update SHALL run at a time on the computer (a lock file in the Hermes root, ignored after 30 minutes).

#### Scenario: Plugin auto-updated
- **WHEN** Hermes's plugin auto-update has installed a plugin version that ships `uqac` 0.0.5 and the installed `uqac` agent is 0.0.3
- **THEN** within the hour the `uqac` agent is updated to 0.0.5, without a command

#### Scenario: Older plugin copy
- **WHEN** an agent's copy of the plugin ships an older `uqac` version than the one installed
- **THEN** the task changes nothing

### Requirement: Status report
`/uqac status` and `hermes uqac status` SHALL list:
- each bundled agent, with its installed version and the version available;
- each required plugin, with its state in every existing Hermes agent: enabled, disabled or missing.

#### Scenario: Status after a complete setup
- **WHEN** every bundled agent is installed and every required plugin is enabled in every agent
- **THEN** the status shows every item as done, and `/uqac init` would have nothing to ask
