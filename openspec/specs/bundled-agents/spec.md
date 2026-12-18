# bundled-agents Specification

## Purpose
The repository carries one or more Hermes agent distributions under `agents/<name>/`. `/uqac init` installs them, keeps them up to date and gathers them in the « uqac » section of Hermes Desktop.

## Requirements

### Requirement: Agent discovery
Each folder `agents/<name>/` that contains a `distribution.yaml` SHALL be a bundled agent. Adding an agent SHALL require only adding its folder: no code change.

#### Scenario: Second agent added
- **WHEN** a folder `agents/<other>/` with a `distribution.yaml` is added to the repository
- **THEN** `/uqac status` and `/uqac init` list it alongside `uqac`

### Requirement: Plugin install sources
`agents/plugins.yaml` SHALL map a plugin name to the source given to `hermes plugins install`. A plugin not listed there SHALL be installed by its own name, which is its Hermes catalog name.

#### Scenario: Plugin with a different install name
- **WHEN** `memory-wiki` is installed
- **THEN** the source `hermes-memory-wiki` is used

### Requirement: Install, update and re-link
An approved agent SHALL be installed with `hermes profile install <dir> -y` when it is missing, or updated with `hermes profile update <name> -y` when its version is older. An installed agent whose update source points elsewhere SHALL be re-linked to the bundled folder by rewriting only the `source:` field of its installed `distribution.yaml`.

#### Scenario: Older version installed
- **WHEN** `uqac` 0.0.1 is installed and the bundle carries 0.0.2
- **THEN** the item reads as an update, and approving it updates the agent to 0.0.2

### Requirement: Fresh install setup
A freshly installed agent SHALL be set up as follows:
- it gets the current agent's model, provider and key, copied from file to file and never printed;
- it is filed in the Desktop section « uqac » (id `sec-uqac`);
- the UQAC plugin is installed and enabled in it, as in every agent;
- it is allowed to start the Cadrage turn (`allow_gateway_injection`).

#### Scenario: Agent ready after install
- **WHEN** the `uqac` agent is installed by `/uqac init`
- **THEN** it answers with the same model as the agent that ran the command, appears in the « uqac » section, and `/uqac cadrage` works in it

### Requirement: Agent instructions
The `uqac` agent's instructions (`SOUL.md`) SHALL be written in French. They SHALL name the `/uqac` commands. They SHALL tell the agent never to install on its own initiative and to follow the `uqac_setup` instructions when `/uqac init` asks.

#### Scenario: Setup turn in the uqac agent
- **WHEN** `/uqac init` starts a turn in the `uqac` agent
- **THEN** the agent follows the `uqac_setup` tool's instructions and installs only the approved items
