# Design

## Context

- The page is one uncompiled ESM file, `desktop/plugin.js` (~990 lines, `jsx()`/`jsxs()` from `react/jsx-runtime`), loaded by Hermes Desktop from `desktop-plugins/uqac-project-management/`. It talks to `dashboard/plugin_api.py` through `pluginCtx.rest`, which only returns JSON.
- Today: `UqacPage` (top bar of project buttons) → `ProjectPhases` (tab row: Tableau de bord + 6 phases) → `ProjectDashboard` (seven `Panel` boxes) or `PHASE_SECTIONS` (Status, Resume, Cards, Restart). Data: `GET /projects` (id, name, folder, phase number, Cadrage counts) and `GET /workspace/{id}/phases` (phases, cards, summary). Both poll (30 s, 15 s).
- Hermes Desktop's design language (its `DESIGN.md`, « Portal design language »): flat navy layers, one brand blue for actions and selection only, rows grouped in one card (no card in a card), status colour only in dots, chips and one label, quiet motion, placeholders shaped like content. Its components reach plugins through `@hermes/plugin-sdk` (`SearchField`, `SegmentedControl`, `Select`, `Skeleton`, `Popover`, `Tooltip`, `Kbd`, `StatusDot`, `Badge`, `Button`, `ConfirmDialog`, `EmptyState`, `ErrorState`, `ScrollArea`); `PageHeader` is not exported.
- The app's Tailwind is compiled from the app's own sources: a class that appears only in a plugin may have no CSS. The current file already works around this with inline styles for its grid.

## Goals / Non-Goals

**Goals:**
- Three views in one route, switched in page state: home → project (dashboard or a phase).
- Every visual value from the app's CSS variables, so light and dark themes and the redesign/classic shells keep working.
- The home list is one request; the open project stays one request (plus audio on demand).
- Keep the existing extension point (`PHASE_SECTIONS`, a section receives `{ phase, project }`).

**Non-Goals:**
- No change to Hermes's own sidebar, Kanban page or chat.
- No editing of cards or deliverables from the page (the agent and Word stay the place for that).
- No new npm dependency or build step; the file stays plain ESM.
- No charts beyond progress bars and the stepper.

## Decisions

1. **Views as page state, not routes.** `UqacPage` keeps `{ view: 'home' | 'project', projectId, tab }` in React state, mirrored in `sessionStorage`, so a reload or coming back to the sidebar item restores the view. Alternative: one route per project (`/uqac-projets/<id>`) — rejected: `ROUTES_AREA` registers fixed paths and the SDK's navigation would rebuild the page on each switch.

2. **Styling: one scoped stylesheet built from the app's variables.** The page mounts a `<style>` element once (id `uqac-page-css`) with classes under `.uqac-page` (`.uqac-card`, `.uqac-tile`, `.uqac-row`, `.uqac-stepper`, …). Their values read the redesign variables with the classic ones as fallback, e.g. `background: var(--portal-surface-card, var(--ui-bg-elevated))`, `color: var(--portal-text-3, var(--ui-text-tertiary))`, radius `var(--portal-radius-card, 6px)`. Status colours use the status roles (`--portal-status-online`, `--portal-status-attention`, `--portal-text-danger`, classic fallbacks `--ui-green`, `--ui-status-warning`, `--dt-destructive`). Alternatives: Tailwind arbitrary classes (may be missing from the app's CSS — the reason inline styles exist today); inline styles everywhere (no hover/focus states, unreadable). Responsive grid: `grid-template-columns: repeat(auto-fill, minmax(min(100%, 300px), 1fr))`.

3. **SDK components first.** Search, filter and sort use `SearchField`, `SegmentedControl` and `Select`; loading uses `Skeleton`; the « ⋯ » menu is a `Popover` with `RowButton`s; status dots use `StatusDot`; shortcuts show with `Kbd` in a `Tooltip`. Each import is guarded: the file reads them from the SDK namespace and falls back to a minimal local version (a plain `input`, buttons) when a component is missing in an older app, so the page never fails to load.

4. **`GET /projects` grows into the home's single source.** For each project it adds: `phase_name`, `steps_done`, `steps_total` (current phase's board), `waiting` (a card blocked), `waiting_step`, `last_activity` (ISO time of the newest event, see 5), `deliverable` ({kind, version}) and `done` (every phase done). Boards are read through `uqac_kanban.board` (never created). A per-project cache keyed on the mtimes of `AGENTS.md`, the phase folders and the board's `kanban.db` keeps the 30 s poll cheap. Alternative: one `/phases` call per card from the page — rejected: N requests every 30 s.

5. **Timeline built on the server from what already exists.** `summary.timeline` merges: cards done (`completed_at`, added to `uqac_kanban._chain`'s card dict; title, result), deliverable versions (`FI_`, `DO_`, `DA_` files: version from the name, time from the history row's date or the file's mtime), question rounds (`## Ronde n` headings of `*Questions-Reponses*.md`, file mtime), files given (`userfileinput/`, mtime). Sorted newest first, capped at 200; the page shows 15 and « Afficher plus ». No new log file is written. Alternative: an event log appended by the agent — rejected: it would miss everything already done and add a write path to keep in step.

6. **In-page audio through a JSON endpoint.** `GET /workspace/{id}/audio?phase=&number=&card=` validates the key (`[a-z0-9-]+`) and the numbers as `open` does, reads the file and returns `{ mime, data: <base64>, size }`; over 20 MB it returns `too_large` and the page falls back to `POST /open` (`what: audio`). The page turns it into a `Blob` URL for one shared `<audio>` element (one recording at a time), revoked when another plays or the view closes. Alternative: a streaming URL — rejected: `pluginCtx.rest` is the only authenticated path and it is JSON-only.

7. **Keyboard on the page root, not the window.** One `keydown` listener on the page's root element (focusable, `tabIndex=-1`, focused when the page opens) ignores events from `input`, `textarea`, `[contenteditable]` and open dialogs (`[role=dialog]`), so Hermes's own shortcuts elsewhere are unaffected. `Esc` closes the « ⋯ » menu or the player first, then goes home.

8. **Stepper replaces the tab row and the « Avancement » diagram's role in navigation.** One `PhaseStepper` component (0 · Installation, 1–6) is used small on home cards (dots only) and full in the project header (numbers + names, current phase emphasised); clicking a phase opens its view, clicking the current project title returns to the dashboard. The dashboard keeps the richer per-phase « Avancement » block (details under each phase) but drops its own click navigation duplicate.

## Risks / Trade-offs

- [A CSS variable name changes in a later Hermes Desktop] → every variable has a classic fallback, and a last literal fallback that reads acceptably in both themes; the page is checked in light and dark during the apply.
- [`GET /projects` gets slower with many projects (boards and folders read for each)] → the mtime-keyed cache; measured with 10 projects, target under 300 ms warm.
- [A base64 recording inflates by a third and sits in memory] → recordings are about 200 KB a minute; the 20 MB cap and one `Blob` at a time.
- [Users who learned the tab row] → the stepper shows the same numbers and names in the same order; the dashboard is still first.
- [An SDK component missing in an older app] → guarded imports with local fallbacks (Decision 3).
- [Removing the top project buttons hides the other projects while one is open] → « ← Projets » is always visible and `Esc` goes home; the home remembers its filter and sort.

## Migration Plan

- Ship in one plugin version; no data migration. Projects, boards and folders are read as before.
- The `PHASE_SECTIONS` extension point and every backend endpoint used today keep their shape; the new fields are additions.
- Rollback: reinstall the previous plugin version; nothing written by the new page needs undoing (it writes only `localStorage`/`sessionStorage` keys prefixed `uqac-`).
