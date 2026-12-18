# uqac-project-management

A Hermes plugin that manages the **Cadrage** (grill interview) of UQAC projects, following the
kickoff grill rules: rounds of at most 5 numbered French questions, each with 2 to 4 lettered
choices (A–D) and one recommended letter, asking until the fixed points are all clear.

## Required plugins

Install and enable these plugins before this one (Hermes Market, or `hermes plugins install <name>`):

| Plugin | Minimum version |
|---|---|
| `kanban-empowered` | 0.5.0 |
| `projects-hub` | 1.1.1 |
| `memory-wiki` | 1.1.4 |
| `sourcebook` | 0.1.2 |

They are declared in `plugin.yaml` under `requires_plugins`. Hermes does not install them for you: when one
is missing it logs a warning and still loads this plugin, after the required ones.

## Commands: `/uqac`

Every UQAC command is under `/uqac`. Each runs only when you type it.

| Command | Where | What it does |
|---|---|---|
| `/uqac init` | any chat on this computer | **Asks Yes / No for each missing item**, with Hermes's choice buttons (`ctx.ask_choice`): first each agent bundled in [`agents/`](agents/) that is not installed or not up to date, then each UQAC plugin missing or off in any agent of this Hermes (the default agent included). Each question says what Yes does. While it installs, a status message in the chat (`ctx.post_message`, edited in place) shows the step under way and each result. Cancelling a question stops there. Where no buttons can be shown, it prints instead the numbered menu below, which installs nothing. |
| `/uqac init` menu | any chat | Numbered, always in the same order: each bundled agent, then each UQAC plugin; ☐ marks what is missing, with what approving it would do. |
| `/uqac init <n> [<n> …]`, `/uqac init all` | any chat | Your approval of those items (numbers or names), or of every ☐ item. An **agent** is installed or updated from `agents/`; a fresh install copies the current agent's model, provider and provider key (`key_env`, copied file to file, never shown), files the agent into a **uqac** section of Hermes Desktop's Agents list and lets `/uqac cadrage` start a turn there (`allow_gateway_injection`). A **plugin** is installed with its Python packages (or turned on) in every agent that lacks it. Only the menu's items can be approved. |
| `hermes uqac init` | a terminal | The same menu, asking `Approve? [y/N]` for each ☐ item. `hermes uqac init 2 5` or `hermes uqac init all` approve without asking. |
| `/uqac cadrage [projet]` | a chat with a bundled agent | Starts the project's Cadrage in that chat. |
| `/uqac status` | any chat, or `hermes uqac status` | For every agent of this Hermes, the state of each UQAC plugin (and the version of bundled agents). |
| `/uqac help` | any chat | The list above. |

`/uqac` is refused in messaging chats (Telegram, Discord, …), so nobody there can install software on this computer.

## Routes (mounted at `/api/plugins/uqac-project-management/`)

| Route | What it does |
|---|---|
| `GET /projects` | Lists projects flagged « Type : UQAC », each with its Cadrage summary. |
| `GET /workspace/{id}/cadrage` | The project's Cadrage state: latest questions file, questions with lettered choices, saved answers, clarity report. |
| `POST /workspace/{id}/cadrage/answer` | Saves one answer (letter choice or free text ≤ 2000 chars), with input checks. |
| `POST /workspace/{id}/cadrage/round` | Records a grill round (≤ 5 questions, lettered choices, one recommended letter) into the next version questions file. |

## Files

- `plugin.yaml` — plugin metadata.
- `assets/uqac.jpg` — the UQAC wordmark logo image (olive-green "UQAC" lettering).
- `dashboard/manifest.json` — dashboard manifest (API-only, hidden tab; no desktop page yet).
- `dashboard/plugin_api.py` — FastAPI router with the routes above.
- `__init__.py`, `uqac_agent.py` — the `/uqac` commands.
- `agents/<name>/` — one Hermes agent distribution per folder (`distribution.yaml`, `SOUL.md`, `config.yaml`). Today: [`agents/uqac/`](agents/uqac/). `/uqac init` installs them from here, so the plugin and its agents always update together.
- `agents/plugins.yaml` — how `/uqac init` installs a plugin whose install name differs from its plugin name.

## Adding an agent

1. Create `agents/<folder>/` with a `distribution.yaml` (its `name` is the agent's name), a `SOUL.md` and a
   `config.yaml` whose `plugins.enabled` lists the plugins it needs.
2. If one of those plugins installs under another name, add it to `agents/plugins.yaml`.
3. Push, update the plugin, then run `/uqac init`.

## Grill rules enforced

- At most **5 questions per round**, numbered, in French.
- Each question has **2 to 4 lettered choices (A–D)**, one **recommended letter**.
- Keep asking until the fixed points (type, goal, in scope, out of scope, audience, constraints,
  deadline, deliverable, sources) are clear; « vas-y » adopts the recommendations (chat side).
- Answers written where agents read them: `0Commun/correspondance/<yyyymmdd>ReponsesCadrage.md`
  when `0Commun/` exists, else `<base>Reponses.md` beside the questions file.

## Limitation

No desktop page yet (hidden tab): the routes are reachable over HTTP only. A page can follow in a later change.
