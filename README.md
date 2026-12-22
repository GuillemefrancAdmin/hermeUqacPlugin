# uqac-project-management

A Hermes plugin that manages the **Cadrage** (grill interview) of UQAC projects, asking its
questions with the official Hermes skill `grill-me` (installed with the `uqac` agent): numbered rounds of
French questions, each with a recommended answer, until the fixed points are all clear.

## Required plugins

Install and enable these plugins before this one (Hermes Market, or `hermes plugins install <name>`):

| Plugin | Minimum version |
|---|---|
| `memory-wiki` | 1.1.4 |
| `sourcebook` | 0.1.2 |

They are declared in `plugin.yaml` under `requires_plugins`. Hermes does not install them for you: when one
is missing it logs a warning and still loads this plugin, after the required ones.

## Commands: `/uqac`

Every UQAC command is under `/uqac`. Each runs only when you type it. Everything the user reads is in French (`/uqac help`, questions, progress, results, errors with what to do next); the `uqac_project` tool's answers, read by the agent only, stay in English. `/uqac help` lists only the five everyday commands: `init`, `newProject`, `resume`, `update`, `status`. The variants below still work. French words are also accepted: `oui` / `non`, `tout`, `texte`, `dossier`, `redemarrer`, and `/uqac nouveau`, `/uqac maj`, `/uqac etat`.

| Command | Where | What it does |
|---|---|---|
| `/uqac init` | any chat on this computer | Starts an agent reply in which the agent asks, with **Yes / No buttons** (Hermes's `clarify` question form), about each missing item: each bundled agent ([`agents/`](agents/)) not installed or not up to date, then each other plugin the UQAC agents need that is missing or off in any agent of this Hermes (the default agent included), then each Hermes built-in toolset they need that is off in any agent: `kanban`, the standard Hermes kanban tools (`hermes -p <agent> tools enable kanban`; off by default in Hermes; Hermes Desktop, CLI and TUI chats use the `cli` platform's toolsets). The plugins and toolsets are listed in [`agents/requirements.yaml`](agents/requirements.yaml). The UQAC boards use the standard Hermes kanban; `kanban-empowered` is not needed. Then, when `kanban.default_assignee` is filled in any agent, the item `kanban-default-assignee`: with it Hermes's dispatcher would run the current step of every UQAC project on its own, so approving it empties the setting. The skill backup is optional: without the shared key and without the GitHub CLI signed in (`gh auth token`), it is not offered, and its script stays quiet. Installing or updating the `uqac` agent also sets up its morning reminder ([`scripts/morning-reminder.py`](scripts/morning-reminder.py)): a Hermes cron job `uqac-morning-reminder` that, every weekday at 8:00, puts in the uqac agent's Inbox the UQAC projects with a card « En attente de vous » (nothing, and no model call, when none waits); the item `uqac-morning-reminder-uqac` is asked only when the agent is current but its reminder is missing or out of date. Last, the skill backup: a Hermes cron job of the `uqac` agent that copies its skills every day at 18:00 to the shared private repository `GuillemefrancAdmin/hermes-uqac-skills`, in `<user folder>/uqac/` ([`scripts/skill-backup.py`](scripts/skill-backup.py), `skill_backup` in [`agents/requirements.yaml`](agents/requirements.yaml)). It signs in with the shared key shipped in `secrets/skill-backup.key`, copied into the agent's `.env`; the agent then asks the user to name their folder (or `/uqac init dossier <nom>`; `folder` also works). The UQAC plugin itself is on by default in every agent: `/uqac init` installs or turns it on wherever it is missing or off, without a question. It then calls the plugin's `uqac_setup` tool with the items answered Yes. Questions, answers and install results stay in the chat. At the end, the agent asks whether to restart Hermes Desktop: on Yes, a helper ([`desktop_panes/restart.cjs`](desktop_panes/restart.cjs), run by the app's own executable as Node) closes the app the normal way, so it records a clean exit and shows no « Hermes didn't close normally » notice ([`desktop_panes/close-app.ps1`](desktop_panes/close-app.ps1); it stops the app by force only if it is still running 20 s later), restarts Hermes's background service (`hermes gateway restart`, with the gateway's own Python: the gateway outlives the app, and only a new one loads the plugins' new code), turns on the panes of `memory-wiki`, `sourcebook` and this plugin's UQAC Projets page (Hermes Desktop keeps them off by default, in its own storage, which no plugin API can change), and opens the app again. |
| `/uqac init restart` | any chat on this computer | The same restart, without questions. To start that reply, it turns on, in the agent it is typed in, the setting Hermes requires for a plugin to start an agent reply (`plugins.entries.uqac-project-management.allow_gateway_injection: true`); typing `/uqac init` is the request for it. |
| `/uqac init text` | any chat | The same questions without the agent: typed in the chat, answered with `/uqac init oui` or `/uqac init non` (`yes` / `no` also work). |
| `/uqac init oui` / `/uqac init non` | the same chat | The answer to a typed question (`/uqac init text`). **Yes** installs it: an agent is installed or updated from `agents/` (a fresh install copies the current agent's model, provider and provider key, `key_env`, copied file to file, never shown; files it into a **uqac** section of Hermes Desktop's Agents list; lets the UQAC plugin start an agent reply there, which `/uqac init` needs); a plugin is installed with its Python packages, or turned on, in every agent that lacks it. **No** skips it until the next round. |
| `/uqac init <n> [<n> …]`, `/uqac init all` | any chat | Approve items by their number in the list, or every missing item, without questions. Only the list's items can be approved. |
| `hermes uqac init` | a terminal | The same menu, asking `Approve? [y/N]` for each ☐ item. `hermes uqac init 2 5` or `hermes uqac init all` approve without asking. |
| `/uqac update` | any chat on this computer, or `hermes uqac update` | Updates the UQAC plugin from its GitHub repository, in every agent that has it: checks with `hermes plugins check-updates`, then runs `hermes -p <agent> plugins update uqac-project-management` where a new commit is available. In a chat, the agent runs it (through `uqac_setup`, action `update`), so it can take longer than a command may. Then it updates the installed UQAC agents to the version shipped in the plugin (`hermes uqac update-agents`), keeping their model, chats and settings. Restart Hermes Desktop afterwards. |
| (automatic) | the gateway, at most once an hour | When Hermes has updated the plugin on its own (plugin auto-update, on by default), the idle task `agent-update` updates the installed UQAC agents to the version shipped in the plugin. It never installs an agent and never goes back to an older version; one update runs at a time. `hermes plugins idle-tasks` shows it and can pause it. |
| `/uqac newProject` | a chat with a bundled agent | Starts a UQAC project. The agent asks the project's name, then asks for the folder to create it in with two buttons, « Parcourir… » (opens the Windows folder dialog, `uqac_project` action `pick_folder`) and « Taper le chemin », then calls the plugin's `uqac_project` tool: it creates `<folder>/<name>/` with `AGENTS.md` (« Type : UQAC »), `0Commun/correspondance/` and one folder per LGGRI phase (`1-fiche-initiative/` … `6-cloture/`, each with a `userreference/` subfolder for the user's questions and answers and a `userfileinput/` subfolder for the files the user selects or attaches), registers it in that agent's Hermes projects, and creates the Hermes kanban board of phase 1 (`<project>-1-fiche-initiative`): one card per step of the process, in order, each card linked to the one before it, no assignee. The board is the reference of where the project stands: one current step (ready), the steps done, the step waiting for you (blocked: a pause, a Word review) and the steps to come (todo); finishing a step makes the next one current (`uqac_project` actions `card_done`, `card_wait`, `card_start`, `card_note`, `card_reopen`, `card_add`, [`uqac_kanban.py`](uqac_kanban.py), steps listed in [`agents/phases.yaml`](agents/phases.yaml)). Leave `kanban.default_assignee` unset in Hermes, or Hermes would start an agent on these cards by itself. The agent then writes the fiche d'initiative with its `fiche-initiative` skill, marking each card done (`uqac_project` action `card_done`). Whenever the agent needs a folder or a file from you (an existing fiche, for example), it shows a « Parcourir… » button; clicking it opens the same kind of dialog (`pick_folder` / `pick_file`, [`scripts/pick-path.ps1`](scripts/pick-path.ps1); `choose folder`/`choose file` on macOS), in front of Hermes; it closes by itself after 5 minutes. When it asks for documents, it offers « Parcourir… (un fichier) » and « Parcourir… (un dossier) ». A document you give the agent for a project (an existing fiche d'initiative, chosen in the dialog or attached in the chat) is copied into the phase's `userfileinput/` folder of the project (`pick_file` / `pick_folder` with `project`, or action `save_file`); a folder is copied with everything in it (at most 2000 files and 1 GB, never a folder that contains the project). Nothing is copied over an existing file or folder, and the agent works on that copy. When a phase is approved, the action `start_phase` moves the project to the next phase in `AGENTS.md` and creates that phase's board. Phase 2, the dossier d'opportunité, follows the skill `dossier-opportunite`: the action `write_dossier` ([`dossier_docx.py`](dossier_docx.py)) writes it in Word on the SCT's « Dossier d'opportunité allégé » template, computes the totals of its tables and reports what does not follow the SCT guide; `read_dossier` reads the user's Word comments. |
| `/uqac resume` | a chat with a bundled agent | Continues a UQAC project where you stopped, in a new chat or days later. `/uqac resume <dossier>` goes straight to that project (the page's « Reprendre » button). The agent lists the UQAC projects (`uqac_project` action `list_projects`, most recent first, « Parcourir… » for another folder), asks which one, then reads its state (action `resume`): the resume note, the phase's kanban cards, the questions and answers, documents added since the review, and the latest fiche with its Word comments. It says where you stopped and asks where to resume: at the board's current step (recommended), or at an earlier step it reopens (the later steps go back to todo, the answers already given are kept). It then continues at that step and never asks again a question already answered. A board made before the steps were chained gets the missing steps, in order, the first time the project is resumed. You can stop at any time: type « pause », or close a question form and choose « Pause : on continue plus tard ». The agent keeps the note up to date after every round (action `save_state`, section « ## Reprise » of the project's `AGENTS.md`), so nothing is lost even if Hermes is closed; the UQAC Projets page shows it in the current phase's tab. |
| `/uqac status` | any chat, or `hermes uqac status` | For every agent of this Hermes, the state of each UQAC plugin (and the version of bundled agents). |
| `/uqac help` | any chat | The five everyday commands, in French. |

`/uqac` is refused in messaging chats (Telegram, Discord, …), so nobody there can install software on this computer.

## Routes (mounted at `/api/plugins/uqac-project-management/`)

| Route | What it does |
|---|---|
| `GET /projects` | Lists projects flagged « Type : UQAC », each with its Cadrage summary. |
| `GET /workspace/{id}/cadrage` | The project's Cadrage state: latest questions file, its questions (`grill-me` rounds with a free-text recommendation, or earlier rounds with lettered choices), saved answers, clarity report. |
| `POST /workspace/{id}/cadrage/answer` | Saves one answer (letter choice or free text ≤ 2000 chars), with input checks. |
| `POST /workspace/{id}/cadrage/round` | Records a grill round (≤ 5 questions, lettered choices, one recommended letter) into the next version questions file. |

## Files

- `plugin.yaml` — plugin metadata.
- `assets/uqac.jpg` — the UQAC wordmark logo image (olive-green "UQAC" lettering).
- `dashboard/manifest.json` — dashboard manifest (API-only, hidden tab; no desktop page yet).
- `dashboard/plugin_api.py` — FastAPI router with the routes above.
- `__init__.py`, `uqac_agent.py` — the `/uqac` commands and the `uqac_setup` tool.
- [`desktop/plugin.js`](desktop/plugin.js) — the **UQAC Projets** page of Hermes Desktop (sidebar, `/uqac-projets`), which replaces the Projects Hub plugin for UQAC projects: the UQAC projects, each with one tab per LGGRI phase showing its status (done, current, upcoming) and its kanban board drawn like Hermes's Kanban page: one column per status (À venir, Étape courante, En cours, En attente de vous, Terminée, plus any other status in use), with Hermes's column colours; each card keeps its step number, the current step shows its last comment and a finished step its result. « Ouvrir dans Kanban » opens Hermes's Kanban page (choose the phase's board there: the page cannot be opened on a given board). To show more in every phase tab, add a component to `PHASE_SECTIONS`. A **+ Nouveau projet** button opens a chat with the uqac agent and sends `/uqac newProject` in it (`host.newChat('uqac')`, then `host.composer.submit` once the agent's backend is connected); on each project, an **À faire maintenant** banner shows the current step of the current phase (a card « En attente de vous » first) and the agent's next action, with **Reprendre** (sends `/uqac resume <dossier>`: the agent goes straight to that project), **Ouvrir la fiche** (the latest `FI_…_V<n>.docx`, in Word), **Ouvrir le dossier d'opportunité** (the latest `DO_…_V<n>.docx`, once phase 2 has one) and **Ouvrir le dossier** (Explorer), through `POST /workspace/{id}/open`. When the app cannot open the chat, the command is copied to the clipboard. The page reads the projects of every agent (the uqac agent's first), once per folder. Each project has a **Supprimer** button: a confirmation lists what will go, then it deletes, everywhere in this Hermes, the project's kanban boards (all phases), its entry in the projects of every agent, the chats about this project only (a chat that also names another UQAC project is kept), and its folder. A drive, a home folder or the Hermes folder is never deleted. Memory Wiki and SourceBook are not touched. If no agent's project list has a UQAC project while its folder and kanban boards are still there, the page adds it back, into the uqac agent's projects (every card names the project's folder; checked at most every 30 s, logged as a warning). A project deleted with « Supprimer » has no boards left, so it never comes back. Like other plugins' panes, it is off until `/uqac init restart` turns it on.
- `agents/<name>/` — one Hermes agent distribution per folder (`distribution.yaml`, `SOUL.md`, `config.yaml`). Today: [`agents/uqac/`](agents/uqac/). `/uqac init` installs them from here, so the plugin and its agents always update together.
- [`agents/phases.yaml`](agents/phases.yaml) — the LGGRI phases: each one's name and the cards of its kanban board. Edit it to change a phase's cards.
- [`agents/requirements.yaml`](agents/requirements.yaml) — the plugins and skills `/uqac init` installs for each agent, and where to install each plugin from. Edit this file to add or remove one.
- `desktop_panes/restart.cjs` — the helper `/uqac init restart` starts: closes Hermes Desktop, turns on the plugins' panes, opens the app again. `desktop_panes/clear-panes.cjs` forgets those choices (used by the reset script). Both run with the app's own executable as Node and use the bundled `desktop_panes/node_modules/classic-level` (Windows x64 build only).
- `scripts/reset-hermes.ps1` — for testing: resets the local Hermes Desktop to a fresh state, keeping only the model setup (`model:` and `providers:` in `config.yaml` and the `.env` keys they name). Chats and the app storage are backed up first. Run `powershell -ExecutionPolicy Bypass -File scripts\reset-hermes.ps1`.

## Versions

The plugin and the agents it ships share one version number: `version` in `plugin.yaml`, `dashboard/manifest.json` and each `agents/<folder>/distribution.yaml`. Raise all of them together, at each change. Once pushed, Hermes updates the plugin on its own (plugin auto-update, daily) or with `/uqac update`, and the agents follow it on their own: nobody has to type `/uqac init`.

## Adding an agent

1. Create `agents/<folder>/` with a `distribution.yaml` (its `name` is the agent's name), a `SOUL.md` and a
   `config.yaml`.
2. In `agents/requirements.yaml`, add an entry under the agent's name with the plugins it needs (with a `source:`
   when a plugin installs under another name) and the skills it needs (Hermes skills-hub identifiers).
3. Push, update the plugin, then run `/uqac init`.

## Why the agent asks the questions

Hermes Desktop cannot show buttons for a plugin command: a command waiting for a click blocks Desktop's connection,
which Desktop closes after 60 seconds (the chat goes blank), and a question asked after the command has returned is
never shown. Buttons do show inside an agent reply, so `/uqac init` starts one and the agent asks with Hermes's
`clarify` form. The `uqac_setup` tool installs only items that are missing right now and only UQAC agents and plugins;
which items the user approved is reported by the agent, so the model has to follow its instructions.

## Grill rules

- The `uqac` agent asks with the **`grill-me`** skill, which `/uqac init` downloads from the Hermes skills hub with the agent ([`agents/requirements.yaml`](agents/requirements.yaml)):
  numbered rounds, in French, each question with a recommended answer, in dependency order.
- The dashboard API below still records rounds in the earlier format (≤ 5 questions, lettered choices A–D).
- Keep asking until the fixed points (type, goal, in scope, out of scope, audience, constraints,
  deadline, deliverable, sources) are clear; « vas-y » adopts the recommendations (chat side).
- Answers written where agents read them: `0Commun/correspondance/<yyyymmdd>ReponsesCadrage.md`
  when `0Commun/` exists, else `<base>Reponses.md` beside the questions file.

## Limitation

No desktop page yet (hidden tab): the routes are reachable over HTTP only. A page can follow in a later change.
