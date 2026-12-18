# uqac — Hermes agent for UQAC projects

A Hermes agent distribution that runs the **Cadrage** (grill interview) of UQAC projects with the
[uqac-project-management](https://github.com/GuillemefrancAdmin/hermeUqacPlugin) plugin.

## Install

```bash
hermes profile install github.com/GuillemefrancAdmin/hermeUqacAgent --alias
```

Then:

1. Pick a model: run `uqac setup`, or choose one in Hermes Desktop for the **uqac** agent.
2. Open a chat with the **uqac** agent and say « configure-toi ». It follows the `uqac-setup` skill: it
   shows the plugin install commands and runs them once you approve.

## Update

```bash
hermes profile update uqac
```

Your model, keys, memories and sessions are kept. `config.yaml` is kept too, unless you pass `--force-config`.

## Contents

| File | Purpose |
|---|---|
| `distribution.yaml` | Agent name, version, minimum Hermes version. |
| `SOUL.md` | The agent's instructions (French): Cadrage rules and working rules. |
| `config.yaml` | Turns on the five required plugins. Model and provider are left to you. |
| `skills/uqac/uqac-setup/` | Installs and turns on the required plugins, with your approval. |
| `skills/uqac/uqac-cadrage/` | How to run a Cadrage round and where answers are written. |

## Required plugins

`uqac-project-management`, `projects-hub`, `kanban-empowered`, `memory-wiki`, `sourcebook`.
Hermes does not install plugins together with an agent; the `uqac-setup` skill does it, one approved command at a time.

## Not included

The Hermes Desktop theme and window layout do not travel in a distribution.
