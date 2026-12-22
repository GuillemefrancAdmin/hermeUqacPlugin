# Proposal

## Why

The UQAC Projets page grew one panel at a time: projects are plain text buttons in a top bar, phases are a row of text tabs, and the dashboard is a stack of same-looking boxes. With several projects it is hard to see at a glance which one needs the user, and the page does not follow Hermes Desktop's current design language (tokens, page header, quiet rows), so it looks older than the app around it. Now that phases 1 to 3 and the spoken step summaries are in service, the page is where users spend their time, and it should be the easiest place to answer « what do I do next, and on which project? ».

## What Changes

- **Projects home**: the page opens on a grid of project cards instead of a top bar of buttons. Each card shows the project's name, its current phase, a mini phase stepper, the progress of the current phase, a « En attente de vous » marker when a step waits for the user, the time of the last activity, and a « Reprendre » button. A header holds the title, the count of projects and of projects waiting for the user, and « + Nouveau projet ».
- **Find and sort**: a search field (name or folder), a filter (Tous · En attente de vous · En cours · Terminés) and a sort (Activité récente · Nom · Phase). The choices are remembered between visits.
- **Project view**: clicking a card opens the project with a back link « ← Projets ». Its header holds the name, a phase badge, « Reprendre » as the one primary action and a « ⋯ » menu (Ouvrir le dossier, Ouvrir le livrable, Recommencer la phase, Supprimer). A clickable phase stepper (0 · Installation, then phases 1 to 6, green done, blue current, grey to come) replaces the row of text tabs; « Tableau de bord » stays the first view.
- **Dashboard restyle**: a row of key-figure tiles (phase, steps done, waiting for you, the latest deliverable, cost when known), then grouped rows instead of nested boxes; skeleton placeholders while loading; light and dark themes through Hermes's design tokens.
- **Activity timeline**: a « Activité récente » section on the dashboard listing, newest first, the steps done, the documents written (each version), the question rounds and the files given, each with its date and phase.
- **Audio in the page**: a done step's « ▶ Écouter » plays its spoken summary inside the page (play, pause, progress), instead of opening Windows's media player; opening in Windows stays available from the player.
- **Keyboard**: `/` or `Ctrl+K` focuses the search, `Esc` goes back to the projects home, `0` to `6` open the dashboard or a phase, `R` resumes the open project. Shortcuts are off while typing in a field.
- **BREAKING (page only)**: the project buttons in the top bar and the phase text tabs are removed; every action they offered is still reachable from the cards, the project header, the stepper or the « ⋯ » menu.

## Capabilities

### New Capabilities
- `projects-page`: the UQAC Projets page of Hermes Desktop — the projects home, finding and sorting projects, the project view with its phase stepper, the dashboard, the phase views with their kanban board, the activity timeline, playing a step's spoken summary and the keyboard shortcuts. It takes over the page requirement that lives today in `new-project`.

### Modified Capabilities
- `new-project`: the requirement « UQAC Projets page with one tab per phase » is removed (moved to `projects-page`, where it is rewritten); the requirement « Spoken summary of each step » changes its page bullet: the summary plays inside the page.

## Impact

- `desktop/plugin.js`: page rewritten around three views (home, project dashboard, phase); uses more of the plugin SDK (`SearchField`, `SegmentedControl`, `Select`, `Skeleton`, `Popover`, `Tooltip`, `Kbd`, `StatusDot`) and the `ds-` token classes.
- `dashboard/plugin_api.py`: `GET /projects` returns per project its phase name, step counts of the current phase, whether a step waits for the user, the latest deliverable and the time of the last activity; `GET /workspace/{id}/phases` adds `summary.timeline`; new `GET /workspace/{id}/audio` returns a step's recording (base64, size-capped) for the in-page player.
- `uqac_kanban.py`: the board's cards also carry their completion time (for the timeline and « last activity »).
- README, the overview of the page in `desktop/plugin.js`'s header comment, and the system diagram of the page if it shows the old tabs.
- No change to the agent, its tools, the project folders or Hermes's configuration; `/uqac init` is not touched.
