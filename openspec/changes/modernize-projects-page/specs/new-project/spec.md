# Spec Delta

## MODIFIED Requirements

### Requirement: Spoken summary of each step
Every `card_done` from the agent SHALL carry `audio`: what was done in the step, told in French in 4 to 8 spoken sentences. The plugin SHALL write it as `<phase folder>/audio/<NN>-<card>.txt` (announced by the project, the phase and the step) and record it as `<NN>-<card>.mp3`, NN being the step's number on the board ([`step_audio.py`](../../../step_audio.py)): Edge's voice `fr-CA-SylvieNeural`, else Hermes's `text_to_speech`, else a French Windows voice (`.wav`).
- A step SHALL be done even when no voice could be made; the reply then says ⚠ and the transcript stays.
- `card_audio` (`card`, `audio`) SHALL record or redo the summary of a step already done.
- `resume` SHALL list the steps done without a summary; the agent SHALL make them with `card_audio`.
- The UQAC Projets page SHALL show « ▶ Écouter » on each done card that has one and play it inside the page (capability `projects-page`, « Spoken summary played in the page »); opening the file in Windows (`POST /workspace/{id}/open`, `what: audio`) stays available.
- `restart_phase` archives the phase's `audio/` folder with its other files.

#### Scenario: Step done
- **WHEN** the agent calls `card_done` for `besoins-portee` of phase 3 with `audio`
- **THEN** `3-dossier-affaires/audio/02-besoins-portee.mp3` and `.txt` exist and the card shows « ▶ Écouter »

## REMOVED Requirements

### Requirement: UQAC Projets page with one tab per phase
**Reason**: The page is redesigned and gets its own capability: it now opens on a projects home, a project opens on its dashboard, and phases are reached through a phase stepper instead of tabs.
**Migration**: See `projects-page`, requirements « Page in the Hermes Desktop sidebar », « Projects home », « Project view » and « Phase view », which keep every behavior of the removed requirement (status per phase, kanban cards, steps planned for a phase without a board, a page read never creating a board, sections added to every phase view).
