# Tasks

The repository has no automated test suite. Backend tasks are verified with the sandbox test hook (`UQAC_TEST_SCRIPT=<file> HERMES_HOME=<sandbox>/hh/profiles/uqac hermes uqac status`) on the sandbox projects; page tasks with the sandbox gateway and headless Chrome (`cdp.mjs`), screenshots in light and dark. Never against the user's real Hermes or real projects.

## 1. Backend data for the home and the timeline

- [x] 1.1 Add `completed_at` (epoch seconds or null) to each card returned by `uqac_kanban._chain` / `board`, and pass it through `_board_cards` in `dashboard/plugin_api.py`; verify on « Test DO » that its done cards carry a time and its todo cards `null`.
- [x] 1.2 Write `_timeline(root, phases)` in `plugin_api.py` (design decision 5: cards done, deliverable versions, question rounds, files given; newest first; capped at 200) and return it as `summary.timeline`; verify on « Test DO » that the newest event is the last step done and that each event has `when`, `phase`, `kind`, `title`.
- [x] 1.3 Extend `GET /projects` with `phase_name`, `steps_done`, `steps_total`, `waiting`, `waiting_step`, `last_activity`, `deliverable`, `done` (design decision 4), reading boards without creating them; verify with « Test DO » (phase 3, 2 / 8) and a sandbox project with a blocked card (`waiting: true`), and that no board appears for an untouched phase.
- [x] 1.4 Add the mtime-keyed cache to `GET /projects`; verify that a second call with no change does not read the boards again (log line) and that `card_done` in the sandbox changes `steps_done` on the next call.
- [x] 1.5 Add `GET /workspace/{id}/audio` (design decision 6: same validation as `open`, base64 body, `too_large` over 20 MB, `not_found` in French); verify a valid step returns `audio/mpeg` data whose decoded size equals the file's, and that `../x`, a wrong number and a missing file return errors.
- [x] 1.6 Document the new fields and the audio endpoint in the README's page paragraph and in `plugin_api.py`'s docstrings; verify `python -m py_compile` on both Python files.

## 2. Page foundation

- [x] 2.1 Add the scoped stylesheet (design decision 2: `.uqac-page` classes from `--portal-*` with `--ui-*` and literal fallbacks, status roles) mounted once; verify it is present once after switching views several times.
- [x] 2.2 Add guarded access to the SDK components with local fallbacks (design decision 3); verify `node --check desktop/plugin.js` and that the page still loads when one component is forced to `undefined` in a test copy.
- [x] 2.3 Replace `UqacPage`'s top bar with view state `{ view, projectId, tab }` mirrored in `sessionStorage` (design decision 1); verify that a reload of the page returns to the same project and tab.
- [x] 2.4 Write the `PhaseStepper` component (compact for cards, full for the project header; done / current / to come from the phases' status); verify both sizes on « Test DO » in a screenshot.
- [x] 2.5 Update the header comment of `desktop/plugin.js` to describe the three views and the extension point; verify it names `PHASE_SECTIONS`, the endpoints and the shortcuts.

## 3. Projects home

- [x] 3.1 Build the home header (title, « N projets · M en attente de vous », « + Nouveau projet » with the existing `sendToUqacChat`) and the project card grid from `GET /projects`; verify the scenario « Two projects, one waiting » with two sandbox projects.
- [x] 3.2 Build the card: name, phase number and name, compact stepper, « k / n étapes » with a progress bar, waiting marker (`StatusDot` + label), relative last activity (« il y a 5 min », « hier », date), « Reprendre »; clicking the card body opens the project; verify the button does not also open the project.
- [x] 3.3 Add the search (name or folder, accents and case ignored), the filter (Tous, En attente de vous, En cours, Terminés) and the sort (Activité récente, Nom, Phase), filter and sort saved in `localStorage` (`uqac-home-filter`, `uqac-home-sort`); verify the scenarios « Searching » and « Only what waits for me », and that a reload keeps filter and sort but clears the search.
- [x] 3.4 Add the empty states (no project; no result for the search or the filter, with « Afficher tous les projets ») and `Skeleton` cards while loading; verify each with a sandbox home that has no UQAC project, then with a search that matches nothing.

## 4. Project view and dashboard

- [x] 4.1 Build the project header: « ← Projets », name, phase badge, « Reprendre » (primary), « ⋯ » menu (Ouvrir le dossier, Ouvrir the latest deliverable, Recommencer la phase, Supprimer) reusing `openInWindows`, the restart flow and `DeleteProjectButton`'s plan, confirmation and report; verify each menu item in the sandbox (Supprimer on a throwaway sandbox project, then back on the home without it).
- [x] 4.2 Put the full stepper under the header and switch between the dashboard and the phase views with it; restyle « À faire maintenant » (waiting step first) as one row with its actions; verify the scenarios « Opening a project », « Going back » and « A step waits for the user ».
- [x] 4.3 Add the key-figure tiles (phase, steps done, waiting, latest deliverable with version, total cost when a dossier gives one); verify the scenario « Project in phase 3 with a dossier d'affaires » (2 664,2 k$) and a phase-1 project without a cost tile.
- [x] 4.4 Restyle the dashboard sections as grouped rows without nested cards (Avancement, Le projet, En attente de vous, Livrables, Chiffres clés, SourceBook, Historique) and `Skeleton` placeholders while `/phases` loads; verify screenshots in light and dark, and that no section draws a card inside a card.
- [x] 4.5 Add « Activité récente » from `summary.timeline` (15 events, « Afficher plus », icon and phase per kind); verify the scenario « A step just done » by running `card_done` in the sandbox while the page is open.

## 5. Phase view and audio

- [x] 5.1 Restyle the phase view (status, resume note, kanban columns, restart) with the new classes, keeping `PHASE_SECTIONS` and its `{ phase, project }` props; verify the scenario « Project in phase 1 » and that a phase without a board says how many steps it will get.
- [x] 5.2 Add the shared audio player: « ▶ Écouter » fetches `/audio`, plays from a `Blob` URL in one `<audio>` element, turns into « ❚❚ Pause » with a progress bar, offers « Ouvrir dans Windows », falls back to `open` on `too_large`, revokes the URL on change or close; verify the scenarios « Listening to a step » and « Missing recording », and that starting a second step stops the first.
- [x] 5.3 Update the `new-project` audio bullet's wording in the README and the phase `.md` files (« plays in the page ») to match the delta; verify by reading the changed lines.

## 6. Keyboard

- [x] 6.1 Add the page-root `keydown` handler (design decision 7): `/` and `Ctrl+K` focus the search, `Esc` closes the menu or the player then goes home, `0`–`6` open the dashboard or a phase, `R` resumes; ignored in fields and dialogs; verify both scenarios of « Keyboard shortcuts » in headless Chrome by dispatching key events.
- [x] 6.2 Add the shortcuts tooltip (`Kbd`) to the page header and list the shortcuts in the README; verify the tooltip text in a screenshot.

## 7. Integration checks

- [x] 7.1 Full pass in the sandbox, light and dark: home with three projects (one waiting, one done in phase 1, « Test DO »), search, filter, sort, open, stepper, every phase, audio, « ⋯ » actions, back, reload; verify with screenshots and no error in the browser console.
- [x] 7.2 Check the cost of `GET /projects` with 10 sandbox projects (warm under 300 ms) and that the page's polling does not create any board (`hermes kanban boards list` unchanged).
- [x] 7.3 Run `openspec validate modernize-projects-page --strict` and fix what it reports.

## Workflow follow-up

- On « commit local and remote »: bump the version in `plugin.yaml`, `agents/uqac/distribution.yaml` and `dashboard/manifest.json` together, never commit the two `.github` files.
- Archive the change once the user has used the new page in their real Hermes Desktop (`/uqac init restart` loads the new pane).
