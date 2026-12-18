# uqac — Hermes agent for UQAC projects

A Hermes agent distribution that runs the **Cadrage** (grill interview) of UQAC projects. It ships inside the
[uqac-project-management](../README.md) plugin, so the plugin and the agent always update together.

## Install

Install the plugin in your default agent:

```bash
hermes plugins install GuillemefrancAdmin/hermeUqacPlugin --enable
```

Then, in a Hermes chat: `/uqac init`. It installs this agent from the plugin's `agents/uqac/` folder, copies your model
and provider to it, files it into a **uqac** section of the Agents list, and lists the plugins to approve, one at a time, with `/uqac setup confirm <plugin>`.

To update: update the plugin (Hermes Market, or `hermes plugins update uqac-project-management`), then `/uqac init`.

## Commands

All commands are under `/uqac`:

| Command | What it does |
|---|---|
| `/uqac init [agent]` | Install the plugin's agents, or only the one named (or update them), then list the plugins to approve. |
| `/uqac setup [agent]` | List the UQAC plugins missing or off in every agent (or only the one named). Installs nothing. |
| `/uqac setup confirm <plugin> [agent]` | Approve one plugin: install it (or turn it on) where it is missing. |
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
`sourcebook`. `/uqac setup` lists them; `/uqac setup confirm <plugin>` installs each one.

## Not included

The Hermes Desktop theme and window layout do not travel in a distribution.
