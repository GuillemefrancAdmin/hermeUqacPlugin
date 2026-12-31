# uqac — Hermes agent for UQAC projects

A Hermes agent distribution that runs the **Cadrage** (grill interview) of UQAC projects. It ships inside the
[uqac-project-management](../README.md) plugin, so the plugin and the agent always update together.

## Install

Install the plugin in your default agent:

```bash
hermes plugins install GuillemefrancAdmin/hermeUqacPlugin --enable
```

Then, in a Hermes chat: `/uqac init`. The agent asks about this agent,
then about each plugin it needs, with Yes / No buttons, and installs what you approve; questions, answers and results
stay in the chat. `/uqac init text` asks typed questions instead, answered with `/uqac init oui` or `/uqac init non`. Approving the agent installs it from
the plugin's `agents/uqac/` folder, copies your model and provider to it and files it into a **uqac** section of the
Agents list. In a terminal, `hermes uqac init` asks yes/no for each item.

To update: update the plugin (Hermes Market, or `hermes plugins update uqac-project-management`), then `/uqac init` and
approve what the menu marks ☐.

## Commands

All commands are under `/uqac`:

| Command | What it does |
|---|---|
| `/uqac init` | Asks Yes / No about this agent and each plugin it needs; nothing installs without a yes. |
| `/uqac init oui` / `non` | Answer the question: oui installs it, non skips it. |
| `/uqac init <n> …` / `/uqac init all` | Approve those items, or every item marked ☐. |
| `/uqac update` | Update the UQAC plugin from GitHub in every agent, then this agent; restart Hermes afterwards. Without it, both update on their own within a day. |
| `/uqac newProject` | Start a project: the agent asks its name and opens a folder dialog for its location, creates it with one folder per phase, then writes the fiche d'initiative. |
| `/uqac resume` | Continue a project where you stopped. |
| `/uqac status` | The state of the UQAC plugins in every agent. |
| `/uqac help` | The five everyday commands (init, newProject, resume, update, status), in French. |

## Contents

| File | Purpose |
|---|---|
| `distribution.yaml` | Agent name, version, minimum Hermes version, and `distribution_owned`: the paths installing or updating the agent copies into it (`SOUL.md`, `config.yaml`, `templates`, `skills`). |
| `SOUL.md` | The agent's instructions (French): the Cadrage procedure and working rules. |
| `config.yaml` | The agent's own settings. Model and provider are left to you. Its plugins and skills are listed in [`../requirements.yaml`](../requirements.yaml). |
| `skills/uqac/fiche-initiative/SKILL.md` | The skill the agent follows to write a fiche d'initiative: input (idea or existing fiche), grill-me rounds, writing from the template, saving as a new version, approval. |
| `templates/fiche-initiative.docx` | Word template of the UQAC fiche d'initiative (form FO-STI-001). The `uqac_project` action `write_fiche` fills its `{{champ}}` placeholders and saves `FI_<AAAAMMJJ>_<Titre-court>_V<n>.docx`. You can restyle it in Word: keep each placeholder alone in its paragraph or cell. Rebuild the default with `python fiche_docx.py`. |
| `templates/fiche-initiative.md` | The fields of the fiche and the agent's instructions for each one. |
| `skills/uqac/dossier-opportunite/SKILL.md` | The skill for phase 2, the dossier d'opportunité: re-read phase 1, analysis of feasibility and alignment, grill-me rounds, solution scenarios, figures, writing in Word, approval. |
| `skills/uqac/dossier-affaires/SKILL.md` | The skill for phase 3, the dossier d'affaires: re-read the approved DO and the SourceBook notebooks, grill-me rounds, comparison of the solutions, the user's choice, benefits, governance, risks, efforts and costs, writing in Word, approval. |
| `skills/uqac/planification-projet/SKILL.md` | The skill for phase 4: charter and management plans, analysis and architecture, backlog, as Word documents (`references/documents-word.md`: how those of phases 4 to 6 are made and saved). |
| `skills/uqac/realisation-projet/SKILL.md` | The skill for phase 5, milestone by milestone: the board of tasks, progress report, decisions, approval of the milestone. |
| `skills/uqac/cloture-projet/SKILL.md` | The skill for phase 6: final deliverables, closing report and review, closing the project. |
| `templates/dossier-affaires.docx` | Word template of the dossier d'affaires (the SCT's « DA allégé »). The `uqac_project` action `write_affaires` fills it, builds its tables (efforts, costs by phase with reserves, annual split, budget impact, funding) and computes their totals and the risks' gravity, and saves `DA_<AAAAMMJJ>_<Titre-court>_V<n>.docx`. Rebuild the default with `affaires_docx.build_template()`; field guide in `dossier-affaires.md`. |
| `templates/dossier-opportunite.docx` | Word template of the dossier d'opportunité (the SCT's « DO allégé »). The `uqac_project` action `write_dossier` fills it, builds its tables and computes their totals, and saves `DO_<AAAAMMJJ>_<Titre-court>_V<n>.docx`. Rebuild the default with `dossier_docx.build_template()`. |
| `templates/dossier-opportunite.md` | The fields of the dossier d'opportunité and the agent's instructions for each one. |
| `templates/dossier-affaires.md` | The fields of the dossier d'affaires and the agent's instructions for each one. |

## Required plugins

`uqac-project-management`, `memory-wiki` (installed as `hermes-memory-wiki`),
`sourcebook`. `/uqac init` lists them in its menu; approve each one there. Listed in [`../requirements.yaml`](../requirements.yaml): edit it to add or remove a plugin.

## Required toolsets

`kanban`: the standard Hermes kanban tools, off by default in Hermes. `/uqac init` asks to turn it on in every agent (`hermes -p <agent> tools enable kanban`). The phase boards are standard Hermes kanban boards.

## Skill backup

Hermes improves the agent's skills on its own while it works (for example `fiche-initiative/references/`).
`/uqac init` asks to set up a Hermes cron job of the `uqac` agent that copies its `skills/` folder, every day at
18:00, to the private GitHub repository `GuillemefrancAdmin/hermes-uqac-skills`, in the folder
`<your folder>/uqac/`. It sends nothing when no skill changed.

Access: the plugin ships a shared key, `secrets/skill-backup.key` (a fine-grained GitHub token with write access
to that one repository only). `/uqac init` copies it into the agent's `.env` as `UQAC_SKILLS_GITHUB_TOKEN`, then
asks the user for a folder name, saved as `UQAC_SKILLS_FOLDER` (or type `/uqac init dossier <nom>`). git gets
the key through environment variables only: it is never on a command line nor in the clone's `.git/config`.
Without the key file, the job falls back to the GitHub CLI signed in on the computer (`gh auth login`) and to the
GitHub login as folder name. The
repository and schedule are in [`../requirements.yaml`](../requirements.yaml) (`skill_backup`); the script is
[`../../scripts/skill-backup.py`](../../scripts/skill-backup.py). See the job with `hermes -p uqac cron list`.

## Required skills

`grill-me` (official Hermes skill, `official/software-development/grill-me`): the agent asks its questions with it. Listed in [`../requirements.yaml`](../requirements.yaml); `/uqac init` downloads it from the Hermes skills hub when you approve this agent.

## Not included

The Hermes Desktop theme and window layout do not travel in a distribution.
