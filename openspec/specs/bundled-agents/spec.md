# bundled-agents Specification

## Purpose
The repository carries one or more Hermes agent distributions under `agents/<name>/`. `/uqac init` installs them, keeps them up to date and gathers them in the « uqac » section of Hermes Desktop.

## Requirements

### Requirement: Agent discovery
Each folder `agents/<name>/` that contains a `distribution.yaml` SHALL be a bundled agent. Adding an agent SHALL require only adding its folder: no code change.

#### Scenario: Second agent added
- **WHEN** a folder `agents/<other>/` with a `distribution.yaml` is added to the repository
- **THEN** `/uqac status` and `/uqac init` list it alongside `uqac`

### Requirement: Requirements file
`agents/requirements.yaml` SHALL be the one place that lists what `/uqac init` installs for each bundled agent, keyed by the agent's name: its `plugins` (each a `name`, with an optional `source` given to `hermes plugins install`) and its `skills` (Hermes skills-hub identifiers). Adding or removing a plugin or a skill SHALL require only editing this file: no code change. A plugin without a `source` SHALL be installed by its own name, which is its Hermes catalog name. The UQAC plugin SHALL always be required, first, even when not listed.

#### Scenario: Plugin added to the file
- **WHEN** a plugin is added under `uqac: plugins:` in `agents/requirements.yaml`
- **THEN** the next `/uqac init` lists it as a pending item, in every agent that lacks it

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
- the UQAC plugin may start an agent reply in it (`allow_gateway_injection`), which `/uqac init` needs;
- its question forms wait 30 minutes for an answer (`agent.clarify_timeout: 1800`; Hermes's default is 90 s). An installed agent without that value SHALL be a pending item.

#### Scenario: Agent ready after install
- **WHEN** the `uqac` agent is installed by `/uqac init`
- **THEN** it answers with the same model as the agent that ran the command, appears in the « uqac » section, and `/uqac init` can start its setup reply in it

### Requirement: Bundled skills
`agents/requirements.yaml` SHALL list, per bundled agent, the skills it needs as Hermes skills-hub identifiers; the `uqac` agent needs `official/software-development/grill-me`. The skills SHALL NOT be copied into the repository: when the user approves an agent in `/uqac init`, the plugin SHALL download each missing skill with `hermes -p <agent> skills install <identifier> --yes`, the way plugins are installed from their source. There SHALL be no separate question per skill, so a fresh setup still fits in one Yes / No form. An installed agent that lacks a required skill SHALL be a pending item.

#### Scenario: Fresh install brings the skill
- **WHEN** the `uqac` agent is installed by `/uqac init`
- **THEN** `hermes -p uqac skills list` shows `grill-me` enabled

#### Scenario: Skill removed later
- **WHEN** `grill-me` is uninstalled from the installed, up-to-date `uqac` agent
- **THEN** `/uqac init` lists the agent with "add the skill grill-me to « uqac », from the Hermes skills hub", and approving it installs the skill

### Requirement: A skill for each phase
The `uqac` agent SHALL come with one skill per phase, kept in `agents/uqac/skills/uqac/`: `fiche-initiative`, `dossier-opportunite`, `dossier-affaires`, `planification-projet`, `realisation-projet` and `cloture-projet`. It stays one agent for the whole project.

#### Scenario: Starting phase 4
- **WHEN** the dossier d'affaires is approved and the user goes on
- **THEN** the agent follows `planification-projet`

### Requirement: Agent instructions
The `uqac` agent's instructions (`SOUL.md`) SHALL be written in French. They SHALL name the `/uqac` commands. They SHALL tell the agent never to install on its own initiative and to follow the `uqac_setup` instructions when `/uqac init` asks.

#### Scenario: Setup turn in the uqac agent
- **WHEN** `/uqac init` starts a turn in the `uqac` agent
- **THEN** the agent follows the `uqac_setup` tool's instructions and installs only the approved items
