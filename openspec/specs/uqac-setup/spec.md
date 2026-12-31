# uqac-setup Specification

## Purpose
`/uqac init` installs the bundled UQAC agents and the plugins they need, in every existing Hermes agent. The user approves each item. In Hermes Desktop, the approval uses Yes / No buttons that stay in the chat with the user's answer.

## Requirements

### Requirement: Only `/uqac init` installs
Installing or updating agents and plugins SHALL happen only through `/uqac init` (or `hermes uqac init`), and only for items the user approved. The UQAC agents SHALL NOT install anything on their own initiative. They tell the user to run `/uqac init` instead.

#### Scenario: Agent asked to install a plugin
- **WHEN** the user asks a UQAC agent in conversation to install the UQAC plugins
- **THEN** the agent tells the user to type `/uqac init` and installs nothing itself

### Requirement: Pending items in a fixed order
`/uqac init` SHALL compute the pending items in a fixed order:
1. Each bundled agent that is not installed, is out of date, or is linked to another source. Approving the `uqac` agent also sets up its morning reminder.
2. Each required plugin that is missing or disabled in at least one existing Hermes agent, including the default agent.
3. Each required toolset that is off in at least one existing Hermes agent.
4. The setting `kanban-default-assignee` when `kanban.default_assignee` is filled in any agent: with it, Hermes's kanban dispatcher would run the current step of every UQAC project on its own. Approving it empties the setting (`hermes -p <agent> config set kanban.default_assignee ""`).
5. The morning reminder `uqac-morning-reminder-uqac`, only when the `uqac` agent is installed and current but its reminder job is missing or out of date (no job, another schedule, another prompt, a `--no-agent` job, or a script that differs from `scripts/morning-reminder.py`).
6. Each skill backup (`skill_backup` in `agents/requirements.yaml`) that is not set up, or out of date, in its agent. The skill backup is optional: without the shared key and without the GitHub CLI signed in (`gh auth token`), it is not offered, and the backup script prints nothing and exits 0 when it cannot sign in.

The required plugins are the plugins listed for each bundled agent in `agents/requirements.yaml`. The UQAC plugin is never a question: it is on by default (see below).

#### Scenario: Fresh machine
- **WHEN** no UQAC agent is installed and none of the required plugins is present
- **THEN** the items are the `uqac` agent followed by `memory-wiki`, `sourcebook` and the `kanban` toolset (the standard Hermes kanban tools, turned on in every agent with `hermes tools enable kanban`), then the `uqac` skill backup when the GitHub CLI is signed in: 5 questions in all (4 without it). The morning reminder is not a question: approving the agent sets it up

#### Scenario: Plugins of an agent not installed yet
- **WHEN** a bundled agent is not installed yet
- **THEN** each plugin it needs is listed as missing in that agent "(once installed)"
- **AND** the UQAC plugin is not listed

### Requirement: Morning reminder of the projects that wait
Installing or updating the `uqac` agent, or approving the reminder item, SHALL copy `scripts/morning-reminder.py` to the agent's `scripts/uqac-morning-reminder.py` and create one Hermes cron job `uqac-morning-reminder` in that agent, every weekday at 8:00 (`0 8 * * 1-5`), delivered to the agent's Inbox, with catch-up on. The script SHALL read the kanban boards read-only and list the blocked cards of UQAC projects (folder with « Type : UQAC » in its `AGENTS.md`): project, phase, card title, days waiting, last comment, and how to continue (`/uqac resume <dossier>`). When no card waits, it SHALL print the wake gate `{"wakeAgent": false}` so that Hermes skips the agent: no model call and no message.

#### Scenario: A project waits
- **WHEN** a UQAC project has a card « En attente de vous » at 8:00 on a weekday
- **THEN** the uqac agent's Inbox gets one message listing it, with « Pour continuer : UQAC Projets → Reprendre, ou /uqac resume <dossier> »

#### Scenario: Nothing waits
- **WHEN** no UQAC card is blocked
- **THEN** the agent is not run and nothing is delivered

### Requirement: Daily copy of the agent's skills to GitHub
When the user approves the skill backup item, `/uqac init` SHALL write `scripts/uqac-skill-backup.py` into the agent's home and create a Hermes cron job `uqac-skill-backup` in that agent (`--no-agent`, on the schedule of `agents/requirements.yaml`), then run the copy once and show its result. Each run copies the agent's `skills/` folder (without Hermes's dot files) into `<folder>/<agent>/` of the shared repository, commits and pushes only when something changed, and prints nothing then.

When the plugin ships the shared key `secrets/skill-backup.key`, `/uqac init` SHALL copy it into the agent's `.env` (`UQAC_SKILLS_GITHUB_TOKEN`) and, after the install results, ask the user one open question for the folder name, saved as `UQAC_SKILLS_FOLDER` through `uqac_setup` `backup_folder` (typed flow: `/uqac init dossier <nom>` or `/uqac init folder <name>`). The key SHALL never appear on a command line, in an error line or in the clone's git config. Without the key file, the job uses the GitHub CLI signed in on the computer and the GitHub login as folder; when the repository does not exist and belongs to that login, it is created private.

#### Scenario: Shared key, folder not named yet
- **WHEN** the user approves the skill backup and a key is shipped
- **THEN** no copy is sent until the user names the folder, and the agent asks for it right after the install results

#### Scenario: Nothing changed
- **WHEN** the job runs and no skill changed since the last copy
- **THEN** nothing is committed and the job output is empty

#### Scenario: Key refused
- **WHEN** the shared key has expired or lost write access
- **THEN** the job output says the key was refused by GitHub, without showing the key

### Requirement: The UQAC plugin is on by default in every agent
`/uqac init` SHALL install or turn on the UQAC plugin in every existing Hermes agent where it is missing or off, including the default agent, without a question: the user chose it by installing it. In the agent flow, this happens when the `uqac_setup` tool lists the items, and the results come before the questions. In the typed and terminal flows, it happens when the round starts. A freshly installed bundled agent gets the plugin too.

#### Scenario: Agent created by the user
- **WHEN** the user has created an agent `other` that lacks the UQAC plugin, and types `/uqac init`
- **THEN** the plugin is installed and turned on in `other`, the chat shows it as done without asking, and the questions follow for the remaining items

#### Scenario: Only the UQAC plugin is missing
- **WHEN** nothing else is pending but the UQAC plugin is off in one agent
- **THEN** `/uqac init` still starts the setup turn, turns the plugin on, and reports that there is nothing to ask

### Requirement: The setup runs in an agent turn
In a local chat, `/uqac init` with no argument SHALL start an agent turn with `inject_message` and return at once. A plugin command that waits for an answer stalls Hermes Desktop: after 60 s the app closes the connection and the chat goes blank. A question asked from a background thread is never shown.

#### Scenario: Command returns at once
- **WHEN** the user types `/uqac init`
- **THEN** the command returns without waiting, and the agent's turn carries the questions

### Requirement: The agent asks with Yes / No buttons
In the setup turn, the agent SHALL:
1. call the `uqac_setup` tool with `{"action": "list"}`;
2. ask every pending item in one `clarify` form, with the choices exactly `Yes` and `No`;
3. call `uqac_setup` with `{"action": "install", "items": [...]}`, passing only the items answered Yes;
4. show the results in the chat.

#### Scenario: Questions and answers stay in the chat
- **WHEN** the user answers the form
- **THEN** the questions, the answers and the installation results are messages in the chat, not popup notifications

### Requirement: At most 5 questions per form
Hermes's `clarify` tool accepts at most 5 questions per call, and this limit is fixed in Hermes. `uqac_setup list` SHALL therefore split the pending items into forms of at most 5 questions, and label them "Form n of N" when there is more than one form. A fresh setup SHALL fit in one form.

#### Scenario: More than 5 pending items
- **WHEN** 7 items are pending
- **THEN** `uqac_setup list` returns "Form 1 of 2" with 5 items and "Form 2 of 2" with 2 items, and the agent makes one `clarify` call per form

### Requirement: The tool installs only approved, pending items
`uqac_setup install` SHALL refuse any name that is not a currently pending UQAC item. It SHALL install the agents first, then the plugins. It SHALL return what was done, followed by what is still missing or, when nothing is missing, a reminder to restart Hermes Desktop. The schema of `uqac_setup` SHALL list every action and parameter that its answers ask the agent to use, `backup_folder` and `name` included.

#### Scenario: Name that is not a UQAC item
- **WHEN** the agent passes a plugin name that is not pending
- **THEN** the tool refuses that name and installs nothing for it

### Requirement: No permission prompt before the questions
When the current agent may not start replies, `/uqac init` SHALL first set `plugins.entries.uqac-project-management.allow_gateway_injection` to `true` in that agent's config. It SHALL then start the agent turn, so the user goes straight to the questions.

#### Scenario: Freshly installed plugin
- **WHEN** `/uqac init` runs in an agent whose config lacks the permission
- **THEN** the permission is written and the Yes / No form appears without an extra approval step

### Requirement: Plugins go into every agent and are turned on
An approved plugin SHALL be installed with its dependencies and enabled in every existing Hermes agent that lacks it, including the default agent. Where it is present but disabled, it SHALL be enabled.

#### Scenario: Plugin present but disabled
- **WHEN** `sourcebook` is installed in `default` but disabled
- **THEN** approving it enables it in `default` and installs and enables it in every other agent that lacks it

### Requirement: Typed fallback
`/uqac init text` SHALL ask the same items as typed questions, one at a time, answered with `/uqac init oui` or `/uqac init non` (`yes`/`no`, `y`/`n`, `o` are also accepted). `/uqac init <n>`, `/uqac init <name>` and `/uqac init all` (or `tout`) SHALL approve items directly. The questions, choices (`Oui` / `Non`), progress and results SHALL be in French. A No answer skips the item for the rest of the session's round. The typed flow is also used when an agent turn cannot be started.

#### Scenario: Answering a typed question
- **WHEN** the user answers `/uqac init non` to the current item
- **THEN** the item is skipped and the next pending item is asked

### Requirement: Restart hint
When every item is done, the setup SHALL tell the user to restart Hermes Desktop: the app builds its slash command list and loads plugins at startup.

#### Scenario: Last item installed
- **WHEN** the last pending item is installed
- **THEN** the result ends with the restart reminder

### Requirement: Restart with the plugin panes on
A required plugin that ships a Desktop pane (`plugins/<name>/desktop/plugin.js`; the app copies it to `desktop-plugins/<name>` only when it starts) has an agent half, which `/uqac init` turns on, and a pane. Hermes Desktop keeps the pane's on/off in its own storage, off by default and locked while the app runs, and no plugin API changes it. When the setup is done and a pane is off, `/uqac init` SHALL offer to restart Hermes Desktop with the panes turned on.

#### Scenario: Setup finished in the agent flow
- **WHEN** the last pending item is installed and a pane is still off
- **THEN** the agent asks one more Yes / No question, « Restart Hermes Desktop now? », and on Yes calls `uqac_setup` with `{"action": "restart"}`; the app reopens with the panes in the left pane

#### Scenario: Only the panes are off
- **WHEN** everything is installed but a required plugin's pane is off, and the user types `/uqac init`
- **THEN** the setup turn starts and asks only the restart question

#### Scenario: Typed or terminal flow
- **WHEN** the user types `/uqac init restart`, or answers y to the restart question of `hermes uqac init`
- **THEN** the same helper runs

#### Scenario: Not Windows, or Hermes Desktop not found
- **WHEN** the app cannot be found
- **THEN** no restart is offered, and the user is told to restart Hermes Desktop themselves

### Requirement: Restart helper
On Yes, the plugin SHALL start a helper outside the app's process tree (a WMI-created process), run by the app's own executable as Node (`ELECTRON_RUN_AS_NODE=1`), so no Node install is needed. The helper SHALL wait about 5 seconds, close Hermes Desktop, set the required plugins' panes to on in the app storage (`hermes.desktop.pluginDecisions.v2`, other choices kept), start the app again, and log each step to `logs/uqac-restart.log`.

#### Scenario: Restart right after the installs
- **WHEN** the restart runs before the app has ever started with the new plugins (no `desktop-plugins/<name>` yet)
- **THEN** the panes are found in `plugins/<name>/desktop/`, their ids are read from each `plugin.js`, and all of them are turned on

#### Scenario: Pane turned off by the user earlier
- **WHEN** the user had turned `sourcebook`'s pane off and approves the restart
- **THEN** the helper sets it on again and keeps every other saved choice

### Requirement: One SourceBook for every UQAC agent
Installing or updating a bundled agent SHALL make `plugin-data/sourcebook/notebooks` of its profile a link (a junction on Windows) to the default agent's `<Hermes root>/plugin-data/sourcebook/notebooks`, so the notebooks it makes show on Hermes Desktop's SourceBook page and the agent reads the same ones, whether or not Hermes loads its `.env`. It SHALL also set `SOURCEBOOK_DATA_DIR` in that `.env`. The notebooks already in the profile SHALL first be copied to the shared folder; of a notebook in both, the one updated last SHALL be used. Nothing SHALL be deleted: the profile's old folder and a replaced notebook are kept beside the shared one, outside `notebooks`. When a step fails, the agent SHALL keep its own folder as it was and the answer SHALL say so. The default agent's settings SHALL be left unchanged.

#### Scenario: Update of the uqac agent with a project notebook
- **WHEN** the uqac agent is updated and `profiles/uqac/plugin-data/sourcebook/notebooks/nb_201cc6e197` exists
- **THEN** the notebook is in `<Hermes root>/plugin-data/sourcebook/notebooks/`, and is still found at its path in the profile, without a restart

#### Scenario: The same notebook in both folders
- **WHEN** the profile's copy was updated after the default agent's
- **THEN** both agents see the profile's copy, and the older one is in `notebooks.anciens-<date>`

#### Scenario: Hermes has a notebook open
- **WHEN** the profile's folder cannot be renamed
- **THEN** the agent keeps its notebooks, and the answer asks to restart Hermes and run `/uqac update` again

#### Scenario: Second update
- **WHEN** the profile's folder is already the link
- **THEN** nothing changes

### Requirement: Optional video renderer
`/uqac init video` SHALL offer to install the renderer of the phase videos, and SHALL install it only after the user approves. Plain `/uqac init` SHALL NOT list it, ask about it or count it as pending. The renderer SHALL go in the plugin's own data folder, at a fixed version, without changing the computer's global packages.

#### Scenario: Plain setup unchanged
- **WHEN** the user types `/uqac init` on a computer without the renderer
- **THEN** the items, their order and the number of questions are the same as before this change

#### Scenario: Renderer asked for
- **WHEN** the user types `/uqac init video` and approves
- **THEN** the renderer is installed in the plugin's data folder, tried once, and the answer says that phase videos can be made

#### Scenario: Node.js or FFmpeg missing
- **WHEN** Node.js 22.19 or later, or FFmpeg, is missing
- **THEN** nothing is installed, and the answer names what is missing and how to get it
