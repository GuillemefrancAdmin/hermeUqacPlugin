# uqac — Hermes agent for UQAC projects

A Hermes agent distribution that runs the **Cadrage** (grill interview) of UQAC projects. It ships inside the
[uqac-project-management](../README.md) plugin, so the plugin and the agent always update together.

## Install

Install the plugin in your default agent:

```bash
hermes plugins install GuillemefrancAdmin/hermeUqacPlugin --enable
```

Then, in a Hermes chat: `/uqac init`. It installs nothing: it lists this agent and the plugins it needs. Approve each
one with `/uqac init confirm <name>`, starting with `/uqac init confirm uqac`, which installs this agent from the plugin's
`agents/uqac/` folder, copies your model and provider to it and files it into a **uqac** section of the Agents list.

To update: update the plugin (Hermes Market, or `hermes plugins update uqac-project-management`), then `/uqac init` and
approve what it lists.

## Commands

All commands are under `/uqac`:

| Command | What it does |
|---|---|
| `/uqac init` | List what is missing (this agent, its plugins in every agent). Installs nothing. |
| `/uqac init confirm <name>` | Approve one item of that list: the agent `uqac` or one plugin. |
| `/uqac cadrage [projet]` | Start a project's Cadrage, in a chat with this agent. |
| `/uqac status` | The state of the UQAC plugins in every agent. |
| `/uqac help` | The list above. |

## Contents

| File | Purpose |
|---|---|
| `distribution.yaml` | Agent name, version, minimum Hermes version. |
| `SOUL.md` | The agent's instructions (French): the Cadrage procedure and working rules. |
| `config.yaml` | Turns on the five required plugins. Model and provider are left to you. |

## Required plugins

`uqac-project-management`, `projects-hub`, `kanban-empowered`, `memory-wiki` (installed as `hermes-memory-wiki`),
`sourcebook`. `/uqac init` lists them; `/uqac init confirm <plugin>` installs each one.

## Not included

The Hermes Desktop theme and window layout do not travel in a distribution.
