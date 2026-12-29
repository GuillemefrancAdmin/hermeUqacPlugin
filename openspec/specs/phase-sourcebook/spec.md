# phase-sourcebook Specification

## Purpose
Each LGGRI phase of a UQAC project has its own SourceBook notebook: the phase's reference documents, its questions and answers, its deliverable and every web reference found during the phase, so that the phase can be searched and reviewed as a whole. The project's notebook and the solutions' notebooks (phase 2) stay as they are.

## Requirements

### Requirement: One notebook per phase
The `uqac_project` tool SHALL make, for each phase, one SourceBook notebook titled « UQAC · <projet> · <N> · <phase> » and write its id in AGENTS.md as « Notebook SourceBook phase N : nb_… (« titre ») ». A notebook deleted in SourceBook SHALL be made again. When SourceBook is not loaded, the tool SHALL say so and the step SHALL go on.

#### Scenario: Phase 1 of a new project
- **WHEN** the first step of phase 1 is accepted (card_done)
- **THEN** AGENTS.md has « Notebook SourceBook phase 1 : nb_… (« UQAC · <projet> · 1 · Fiche d'initiative ») » and the notebook holds the phase's documents

### Requirement: The phase's documents in its notebook
The phase's notebook SHALL hold every file of the phase's `userfileinput/` and `userreference/` folders and the latest version of its Word deliverable (FI, DO or DA). It SHALL be brought up to date at the start of the phase (start_phase), after each finished step (card_done) and on « phase_sourcebook »; a file already read and not changed since SHALL not be read again. A failed update SHALL never stop the step.

#### Scenario: Nothing changed
- **WHEN** « phase_sourcebook » runs twice with no new file
- **THEN** the second run adds nothing and answers « up to date »

### Requirement: Every web reference recorded
Every web page the agent finds or reads during a phase (web search, page read, sources of a deep research) SHALL be recorded with « web_refs » (« refs »: url, title, note): one line « - [titre](url) — note » in `<phase>/userreference/<AAAAMMJJ>_<code>_References-web.md`, a URL already listed being skipped, then added to the phase's notebook. A page already read into another UQAC notebook SHALL be copied from it rather than fetched again.

#### Scenario: A page found during the dossier d'opportunité
- **WHEN** the agent calls « web_refs » in phase 2 with a page's URL and title
- **THEN** the page is listed in `2-dossier-opportunite/userreference/<date>_DO_References-web.md` and is a source of the phase 2 notebook

#### Scenario: Same page given twice
- **WHEN** the agent records a URL already listed, with or without parentheses in it
- **THEN** nothing is added and the answer says it was already there
