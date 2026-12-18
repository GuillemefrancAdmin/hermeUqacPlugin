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
| `/uqac init` | any chat on this computer | **Installs nothing.** Replies in the chat with the state of each bundled agent ([`agents/`](agents/)) and each UQAC plugin in every agent of this Hermes (the default agent included), then asks about the first missing item: what approving it would do, and how to answer. |
| `/uqac init yes` / `/uqac init no` | the same chat | Your answer, which stays in the chat under the question. **Yes** installs it: an agent is installed or updated from `agents/` (a fresh install copies the current agent's model, provider and provider key, `key_env`, copied file to file, never shown; files the agent into a **uqac** section of Hermes Desktop's Agents list; lets `/uqac cadrage` start a turn there); a plugin is installed with its Python packages, or turned on, in every agent that lacks it. **No** skips it until the next `/uqac init`. The reply shows the result, then the next question. Questions, answers and results all stay in the chat: no pop-up. |
| `/uqac init <n> [<n> …]`, `/uqac init all` | any chat | Approve items by their number in the list, or every missing item, without questions. Only the list's items can be approved. |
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

## Why no Yes / No buttons

Hermes offers plugin commands buttons (`ctx.ask_choice`), but a command that waits for a click keeps Hermes Desktop's
connection busy, and Desktop closes the connection after 60 seconds (`ws dispatch lane stalled`): the chat goes blank.
So each question is answered with its own short command, `/uqac init yes` or `/uqac init no`.

## Grill rules enforced

- At most **5 questions per round**, numbered, in French.
- Each question has **2 to 4 lettered choices (A–D)**, one **recommended letter**.
- Keep asking until the fixed points (type, goal, in scope, out of scope, audience, constraints,
  deadline, deliverable, sources) are clear; « vas-y » adopts the recommendations (chat side).
- Answers written where agents read them: `0Commun/correspondance/<yyyymmdd>ReponsesCadrage.md`
  when `0Commun/` exists, else `<base>Reponses.md` beside the questions file.

## Limitation

No desktop page yet (hidden tab): the routes are reachable over HTTP only. A page can follow in a later change.
