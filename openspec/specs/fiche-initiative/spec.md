# fiche-initiative Specification

## Purpose
Phase 1 of a UQAC project, « Fiche d'initiative »: how the agent collects the user's documents and answers, writes the fiche as a versioned Word document (form FO-STI-001), reads the user's Word comments, and starts phase 2 once the fiche is approved. Project creation is in the new-project capability.

## Requirements

### Requirement: Phase 1 has eight ordered steps
The phase 1 board SHALL hold the cards `initialisation`, `revue`, `depart`, `personnes`, `besoin`, `qualification`, `redaction` and `approbation`, in that order, as listed in `agents/phases.yaml`. Finishing a card with `card_done` SHALL make the next card the current step.

#### Scenario: Finishing a step
- **WHEN** the agent finishes the « Initialisation du projet » card with `card_done`, once the project exists and the user chose « C'est tout » or « Aucun document »
- **THEN** the « Revue des documents de référence » card becomes the current step

### Requirement: Reference documents are asked first
Once the project exists, the agent SHALL ask, before any other question, whether the user has reference documents, with the choices « Parcourir… (un fichier) », « Parcourir… (un dossier) », « Coller du texte » and « Aucun document ». After each document, the agent SHALL ask again with « C'est tout » in place of « Aucun document ».

#### Scenario: No document
- **WHEN** the user chooses « Aucun document »
- **THEN** no review is written and the agent asks for the idea or the existing fiche

### Requirement: Documents are copied into the phase folder
A document the user gives during phase 1 SHALL be copied into `1-fiche-initiative/userfileinput/` of the project (`pick_file` or `pick_folder` with `project`, or `save_file` for a typed path or an attached file), as capability `project-files` describes, and the agent SHALL work on that copy, not on the original.

#### Scenario: Typed path
- **WHEN** the user types the path of a file in the free line
- **THEN** the agent calls `save_file` with that path, and the copy is listed in `userfileinput/`

### Requirement: Every reference document is reviewed before questions
The agent SHALL list the documents with `list_references`, read every listed file in full, and write `1-fiche-initiative/userreference/<AAAAMMJJ>_FI_Revue-documents.md` before asking any question beyond the document choice. The review's document count SHALL equal the count of the list.

#### Scenario: Unreadable file
- **WHEN** a listed file cannot be read
- **THEN** the review notes it as illegible and does not invent its content

### Requirement: Questions and answers are logged by theme
Each question asked to the user, with its answer, SHALL be recorded in `1-fiche-initiative/userreference/` in the file of its theme: `<AAAAMMJJ>_FI_Questions-Reponses_<theme>.md`, for the themes 1-Projet, 2-Personnes, 3-Besoin, 4-Qualification and 5-Approbation. Entries SHALL be appended, not rewritten, and an unanswered question SHALL read « Réponse : À préciser ».

#### Scenario: Project creation starts the 1-Projet file
- **WHEN** `create` makes the project
- **THEN** `1-fiche-initiative/userreference/<AAAAMMJJ>_FI_Questions-Reponses_1-Projet.md` holds the questions for the project name and folder, with the answers

### Requirement: Question rounds use choice forms
The agent SHALL ask question rounds with `clarify` forms of at most five questions each, with its recommendation as the first choice. The theme 3-Besoin SHALL get at least two discovery rounds unless the user says « vas-y », which adopts every recommendation.

#### Scenario: Known information is not asked again
- **WHEN** the existing fiche already states a fact
- **THEN** the agent repeats the fact and asks only for what is vague, contradictory or missing

### Requirement: The fiche is written as a Word file with versions
The agent SHALL write the fiche only with `write_fiche`, which saves `1-fiche-initiative/FI_<AAAAMMJJ>_<Titre-court>_V<n>.docx`. The version `n` SHALL be one more than the highest version already written in the folder or in the history, and an earlier version SHALL never be overwritten.

#### Scenario: Second write
- **WHEN** `write_fiche` runs after V1 exists
- **THEN** a new file ending in `_V2.docx` is saved and `_V1.docx` is unchanged

### Requirement: Fields fill the Word template
`write_fiche` SHALL fill `templates/fiche-initiative.docx` from the `fiche` object. A text with line breaks SHALL become one paragraph per line, `benefices` and `parties_prenantes` SHALL become one bullet per item, a line of a text that starts with « - » SHALL become a bullet too (also in the dossiers of phases 2 and 3), and a missing or empty field SHALL read « À préciser ». Control characters (text pasted from a PDF) SHALL be left out, in the three Word documents, so that the file opens.

#### Scenario: Missing field
- **WHEN** the `fiche` object has no `cartographie`
- **THEN** the field reads « À préciser » in the Word file

### Requirement: Layout of the Word documents
The three Word documents SHALL use the no-break spaces of French, so that no line starts with « ; », « : », « ! », « ? », « » », « % » or « $ » and no number is cut at its thousands; `read_*` SHALL report them as plain spaces. A table's header row SHALL stay on the page of the first row below it. « À préciser » SHALL never be cut inside a word in a narrow column. The fiche SHALL NOT end with a blank page: the paragraph Word needs after its last table is 1 point high.

Each document SHALL open on a navy band with the university, the document's name and, on it, the date (fiche) or the project's title (dossiers), underlined in the colour its phase has on the UQAC Projets page; its text SHALL stay readable in a program that does not draw the band. In the dossiers d'opportunité and d'affaires the band and the identity table SHALL make a cover page without a footer; the fiche, a two-page form (FO-STI-001), SHALL have the band but no cover page. The order and the titles of the official templates' sections SHALL NOT change. Tables SHALL have a dark header, light horizontal lines and rows shaded one in two.

#### Scenario: Semicolon in a long paragraph
- **WHEN** a field contains « (hypothèse à confirmer) ; ampleur : À préciser »
- **THEN** the spaces before « ; » and « : » are no-break spaces in the Word file, and `read_fiche` gives the text as it was written

#### Scenario: The history table ends at the bottom of a page
- **WHEN** the last row of « Historique du flux » fills page 2
- **THEN** the document has 2 pages, not a blank third one

#### Scenario: Cover of a dossier
- **WHEN** a dossier d'affaires is written
- **THEN** page 1 has the band, the title and the identity table only, and « Historique des versions » starts page 2

### Requirement: History table has a Version column
The « Historique du flux » table SHALL have the columns Version, Acteur, Action and Date, with one row per entry of `historique`. A row without a version SHALL show « — ». The rows of a fiche from the STI system SHALL become V1, and the agent's own row SHALL carry the version that `write_fiche` writes.

#### Scenario: Fiche from the STI system
- **WHEN** the existing fiche has rows without a version and no version was written before
- **THEN** those rows show V1 and the first agent version is V2

### Requirement: write_fiche reports its outcome
`write_fiche` SHALL answer ✓ with the saved path and a link when the file is written, ⚠ listing the fields not in the template when there are some, or ✗ with the reason when `fiche` is not an object or the file cannot be written. It SHALL NOT judge whether the content is complete.

#### Scenario: Unknown field
- **WHEN** the `fiche` object has a field the template does not have
- **THEN** the file is written, and the answer names that field as ignored

### Requirement: read_fiche reports the user's Word comments
`read_fiche` SHALL read the latest fiche, or the `path` given, and report its current text, each comment with its author, date, place, anchored text, replies and resolved state, and each tracked insertion or deletion.

#### Scenario: Latest version with comments
- **WHEN** the user has commented the fiche in Word and saved it
- **THEN** the report lists each comment with the text it points at, and marks comments marked resolved as « oui »

### Requirement: A document's path may start from the project
`read_fiche`, `read_dossier`, `read_affaires` and `open_file` SHALL accept a full path or a path from the project's folder. A path that exists as written SHALL be used as is, even when it holds `%NAME%`.

#### Scenario: Path from the project's folder
- **WHEN** `read_fiche` gets `1-fiche-initiative/FI_20261229_Labo_V1.docx`
- **THEN** that file of the project is read

### Requirement: read_fiche warns about unsaved or locked files
When Word holds the fiche open, `read_fiche` SHALL warn that unsaved changes are not in the report. When Word has the file locked, it SHALL answer ✗ and ask the user to save and close the document.

#### Scenario: File locked by Word
- **WHEN** the file cannot be opened for reading because Word holds it
- **THEN** the answer starts with ✗ and asks the user to save and close it

### Requirement: Comments are checked before a new version
Before writing a new version, the agent SHALL give each unresolved comment one verdict (« Intégrer », « Intégrer avec ajustement », « À clarifier » or « Ne pas intégrer »), show the verdicts, ask the user about each comment that is not « Intégrer », and record each one in the 5-Approbation file.

#### Scenario: Comment that contradicts a document
- **WHEN** a comment contradicts a reference document
- **THEN** the verdict is « Ne pas intégrer » and the user decides before the fiche changes

### Requirement: Approval starts phase 2
When the user chooses « Approuver », the agent SHALL finish the approval card and call `start_phase` with phase 2. That SHALL set « Phase courante » to 2 in `AGENTS.md` and create the phase 2 board. The fiche is submitted in the STI system by the user, not by the plugin.

#### Scenario: Approval
- **WHEN** the user chooses « Approuver » for V2
- **THEN** the approval card is done, « Phase courante » reads « 2 · Dossier d'opportunité », and the phase 2 board exists

### Requirement: Approval choices
The approval question SHALL offer « Approuver », « Modifier selon mes commentaires dans Word », « Rejeter » and « Ouvrir la fiche dans Word ». « Rejeter » SHALL pause the project and offer to record the decision in Memory Wiki.

#### Scenario: Open the fiche
- **WHEN** the user chooses « Ouvrir la fiche dans Word »
- **THEN** `open_file` opens the `.docx` with its default application, and the question is asked again
