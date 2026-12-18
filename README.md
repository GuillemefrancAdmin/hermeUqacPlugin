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

## Grill rules enforced

- At most **5 questions per round**, numbered, in French.
- Each question has **2 to 4 lettered choices (A–D)**, one **recommended letter**.
- Keep asking until the fixed points (type, goal, in scope, out of scope, audience, constraints,
  deadline, deliverable, sources) are clear; « vas-y » adopts the recommendations (chat side).
- Answers written where agents read them: `0Commun/correspondance/<yyyymmdd>ReponsesCadrage.md`
  when `0Commun/` exists, else `<base>Reponses.md` beside the questions file.

## Limitation

No desktop page yet (API-only, hidden tab): the routes are reachable over HTTP only. A page can
follow in a later change.