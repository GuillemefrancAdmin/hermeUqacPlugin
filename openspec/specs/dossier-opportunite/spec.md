# dossier-opportunite Specification

## Purpose
Phase 2 of a UQAC project, the dossier d'opportunité: the project's SourceBook notebook and its research, one notebook per proposed solution, the phase's board and steps, and the Word dossier written by `write_dossier` and read by `read_dossier`.

## Requirements

### Requirement: Phase 2 board
When `start_phase` runs for phase 2, the plugin SHALL create the board `<project slug>-2-dossier-opportunite` with seven cards in order: `sourcebook`, `faisabilite`, `valider-analyse`, `options`, `evaluer-options`, `redaction`, `approbation`. The agent SHALL finish each card with `card_done`.

#### Scenario: Fiche d'initiative approved
- **WHEN** the user approves the fiche d'initiative and the agent calls `start_phase` with phase 2
- **THEN** `AGENTS.md` shows « Phase courante : 2 · Dossier d'opportunité » and the board holds the seven cards, the first being `sourcebook`

### Requirement: Project SourceBook notebook
`uqac_project` `create_sourcebook` SHALL create the notebook « UQAC · <projet> » once and write its id in `AGENTS.md` as the line « Notebook SourceBook : nb_… ». A later call SHALL keep that notebook. When the SourceBook plugin is not loaded, the tool SHALL create nothing and answer with an error asking the user to run `/uqac init` and restart Hermes.

#### Scenario: First call
- **WHEN** `create_sourcebook` is called on a project that has no SourceBook notebook
- **THEN** the notebook « UQAC · <projet> » exists and `AGENTS.md` holds the line « Notebook SourceBook : nb_… » with its id

#### Scenario: SourceBook not loaded
- **WHEN** `create_sourcebook` is called while the SourceBook plugin is not loaded
- **THEN** the tool answers with an error naming `/uqac init`, and the agent continues without a notebook and notes « SourceBook à constituer »

### Requirement: Project documents in the notebook
The tool SHALL add to the notebook the latest fiche d'initiative and the `userreference/` and `userfileinput/` folders of each phase that holds files. Each call SHALL report how many sources are new, and SHALL list the files it could not read.

#### Scenario: Re-run after a new document
- **WHEN** `create_sourcebook` is called again after the user gave a new document
- **THEN** the reply says the notebook was « kept » and counts the new sources, without creating another notebook

### Requirement: Objective and research subjects
`create_sourcebook` SHALL return the project's objective from the latest fiche: the title, « Situation souhaitée », « Difficultés » and « Bénéfices ». The agent SHALL derive 4 to 8 research subjects from this objective and SHALL run `sourcebook_deep_research` with `depth` « deep » on each subject, on the project's notebook.

#### Scenario: Subjects researched
- **WHEN** the objective has been returned
- **THEN** the agent shows its list of 4 to 8 subjects and runs one deep research per subject without asking the user a question about them

### Requirement: État de l'art file
After the research, the agent SHALL write `2-dossier-opportunite/userreference/<yyyymmdd>_DO_Etat-de-l-art.md` from `sourcebook_search` results, and SHALL save the same summary in the notebook as a note titled « État de l'art — <JJ/MM/AAAA> ». Each fact SHALL cite its source; a deduction SHALL be marked « (déduit) ».

#### Scenario: Summary written
- **WHEN** the deep researches of the project's subjects are finished
- **THEN** the file `<yyyymmdd>_DO_Etat-de-l-art.md` exists, and the notebook holds the note « État de l'art — <JJ/MM/AAAA> »

### Requirement: One notebook per proposed solution
For each proposed solution except the status quo, `create_sourcebook` with `solution` SHALL create the notebook « UQAC · <projet> · <solution> » once, add the line « Notebook SourceBook solution « <solution> » : nb_… » to `AGENTS.md`, and add the state of the art and the options file as context. A repeat call for the same solution, compared without case, SHALL keep the same notebook.

#### Scenario: Solution notebook
- **WHEN** the agent calls `create_sourcebook` with the solution « Solution infonuagique » and then again with the same name
- **THEN** one notebook « UQAC · <projet> · Solution infonuagique » exists, its line is in `AGENTS.md`, and both calls return the same id

### Requirement: Analysis before questions
Before asking the user any question, the agent SHALL read all of phase 1 (the fiche, the document review and every questions-and-answers file) and each new document copied to `2-dossier-opportunite/userfileinput/`. It SHALL then write `<yyyymmdd>_DO_Analyse.md` listing what is established, the alignment, the first feasibility view and what is missing.

#### Scenario: New documents given
- **WHEN** the user gives new documents for phase 2
- **THEN** the agent reads each one in full, and `<yyyymmdd>_DO_Analyse.md` gives for each missing item the question to ask

### Requirement: Question rounds by theme
Each round of questions in phase 2 SHALL be appended, after the round, to `2-dossier-opportunite/userreference/<yyyymmdd>_DO_Questions-Reponses_<theme>.md`. The themes SHALL be `1-Contexte`, `2-Besoins`, `3-Portee`, `4-Options`, `5-Echeancier-Budget` and `6-Planification`, and the approval uses `7-Approbation`. A round SHALL hold at most 5 questions.

#### Scenario: Round answered
- **WHEN** the user answers a round on the context
- **THEN** its questions, sections, recommendations and answers are appended to `<yyyymmdd>_DO_Questions-Reponses_1-Contexte.md`

### Requirement: Dossier written in Word
`uqac_project` `write_dossier` SHALL fill the SCT « Dossier d'opportunité allégé » template and save `2-dossier-opportunite/DO_<yyyymmdd>_<Titre-court>_V<n>.docx`, where n is one more than the highest version already in the folder. It SHALL never overwrite a version, and a missing status SHALL default to « Brouillon ».

#### Scenario: Second version
- **WHEN** `write_dossier` runs and `DO_<yyyymmdd>_<Titre-court>_V1.docx` already exists
- **THEN** the tool saves a `_V2.docx` file and the reply gives its link

### Requirement: Totals computed by the tool
The tool SHALL compute every total, sub-total, grand total and percentage of the dossier's tables: the efforts, the planning budget with its reserves for aléas and imprévus, the annual split and the sum of the planning budget. The agent SHALL give only the parts. A total that is not known SHALL have « À préciser » as its percentage, never « 100 % ». A percentage that is not whole SHALL have one decimal (« 62,5 % »). A short table SHALL not be cut by a page break, and a row that names the part of the table below it SHALL stay on the page of that part. The same holds in the dossier d'affaires.

#### Scenario: Planning budget with reserves
- **WHEN** the planning budget has rows and reserves
- **THEN** the table shows a sub-total before reserves, a sub-total for reserves, the grand total, and each line's percentage of that grand total

#### Scenario: Only the total of the planning is known
- **WHEN** the split of the planning budget by category is unknown, but the annual split (4.4) gives its total
- **THEN** 3.2 and the grand total of 4.3 show that total, the unknown parts stay « À préciser », and the reply still lists them

### Requirement: SCT guide checks
After saving, `write_dossier` SHALL list each point that does not follow the SCT guide under « ⚠ À revoir selon le guide du SCT »: no criterion at « Oui » (1.2), no status quo (2.2), not 2 to 4 milestones (4.1), or an annual split that does not equal the planning budget (4.4). It SHALL also list every figure that is missing, unreadable, misnamed or ignored (3.1, 3.2, 4.2 to 4.4), every malformed row left out, every field left empty (in one line; an empty list means « none »), and the check of 4.4 when missing figures prevent it. The file SHALL still be saved.

#### Scenario: Split does not balance
- **WHEN** the annual split totals a different amount from the planning budget
- **THEN** the dossier is saved and the reply lists « 4.4 : la répartition annuelle totalise … les deux doivent être égaux »

### Requirement: Review and approval in Word
`uqac_project` `read_dossier` SHALL read the dossier d'opportunité and the user's Word comments. When the user approves, the agent SHALL finish the card `approbation` and call `start_phase` with phase 3; when the user asks for changes, the agent SHALL write the next version with the history line « Révision V<n+1> selon les commentaires de <auteur(s)> ».

#### Scenario: Changes requested
- **WHEN** the user chooses « Modifier selon mes commentaires dans Word »
- **THEN** the agent reads the comments, gives a verdict for each unresolved one, and writes version V<n+1> with the history line

#### Scenario: Approved
- **WHEN** the user chooses « Approuver »
- **THEN** the card `approbation` is done and `AGENTS.md` shows « Phase courante : 3 · Dossier d'affaires »
