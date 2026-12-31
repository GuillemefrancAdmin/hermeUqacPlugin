# dossier-affaires Specification

## Purpose
Phase 3 of a UQAC project, the dossier d'affaires: the board and steps, the re-reading of the approved dossier d'opportunité and the SourceBook notebooks, the comparison and choice of the solution, the computed efforts, costs, funding and risks, and the Word dossier written by `write_affaires` and read by `read_affaires`.

## Requirements

### Requirement: Phase 3 board
When `start_phase` runs for phase 3, the plugin SHALL create the board `<project slug>-3-dossier-affaires` with eight cards in order: `relecture`, `besoins-portee`, `comparer`, `choisir`, `benefices-risques`, `efforts-couts`, `redaction`, `approbation`. The agent SHALL finish each card with `card_done`.

#### Scenario: Dossier d'opportunité approved
- **WHEN** the user approves the dossier d'opportunité and the agent calls `start_phase` with phase 3
- **THEN** `AGENTS.md` shows « Phase courante : 3 · Dossier d'affaires » and the board holds the eight cards, the first being `relecture`

### Requirement: Re-reading before questions
Before any question, the agent SHALL read the approved dossier d'opportunité, the phase 2 deliverables and questions, and the notebooks of the project and of each solution listed in `AGENTS.md`. New documents SHALL be copied to `3-dossier-affaires/userfileinput/`, added to the project notebook with `create_sourcebook`, and summarized in `<yyyymmdd>_DA_Point-de-depart.md`.

#### Scenario: Point de départ written
- **WHEN** the user has given the new documents for phase 3
- **THEN** each one is read in full and `<yyyymmdd>_DA_Point-de-depart.md` lists the scenarios kept for analysis, their notebooks and what is missing for each

### Requirement: Question rounds by theme
Each question round of phase 3 SHALL be appended to `3-dossier-affaires/userreference/<yyyymmdd>_DA_Questions-Reponses_<theme>.md` after the round. The themes SHALL be `1-Besoins`, `2-Portee`, `3-Parties-prenantes`, `5-Resultats-Benefices`, `6-Gouvernance-Risques` and `7-Efforts-Couts`. A round SHALL hold at most 5 questions.

#### Scenario: Scope round
- **WHEN** the user answers the round on scope
- **THEN** the answers, with the sections and recommendations, are appended to `<yyyymmdd>_DA_Questions-Reponses_2-Portee.md`

### Requirement: Solution comparison file
The agent SHALL compare the status quo and each scenario kept at the dossier d'opportunité, using criteria it justifies, and SHALL write `3-dossier-affaires/userreference/<yyyymmdd>_DA_Comparaison.md`. Missing facts SHALL come from a targeted `sourcebook_deep_research` on that solution's own notebook; a recommendation SHALL be marked « (déduit) ».

#### Scenario: Status quo compared
- **WHEN** the comparison is written
- **THEN** the table of solutions includes the status quo with its cost, duration, external share, hosting, advantages, drawbacks and sources, and a missing figure is « À préciser »

### Requirement: User chooses the solution
The agent SHALL ask with `clarify` which solution the user recommends, one option per compared solution, the agent's recommendation first and marked « (recommandée) ». The answer and its reasons SHALL be recorded in `<yyyymmdd>_DA_Questions-Reponses_4-Solution.md`. The dossier SHALL mark exactly one solution as recommended.

#### Scenario: Recommendation chosen
- **WHEN** the user picks a solution in the choice form
- **THEN** the answer and the reasons are recorded in the 4-Solution file, and the comparison file records the decision

### Requirement: Efforts and execution costs
`write_affaires` SHALL compute the person-days of the planning and of the execution (internal, external, total and percentages), the grand total, the internal-to-external ratio and the number of people in the execution. It SHALL compute the costs (5.1) by phase, the reserves for aléas and imprévus, the execution total after reserves and the grand total, all in k$, and the reserves as a percentage of the execution cost before reserves.

#### Scenario: Costs computed
- **WHEN** the planning and execution costs and their reserves are given
- **THEN** the tool gives the totals and the percentage of reserves, and the agent gives no total itself

### Requirement: Annual split, impact and funding
`write_affaires` SHALL compute the annual split of the planning and execution costs (5.2), the budget impact by year for amortization and recurrence, actual and new (5.3), and the funding by year (5.4). It SHALL report « 5.2 : … les deux doivent être égaux » when a split differs from its cost, and « 5.4 : … » when the funding differs from the total cost. An unknown amount SHALL be « À préciser », without a unit, in every table; while no source of funding is given, the totals of 5.4 SHALL be « À préciser », not 0.

#### Scenario: Funding not known
- **WHEN** the dossier has no source of funding
- **THEN** every total of 5.4 is « À préciser »

#### Scenario: Funding does not match
- **WHEN** the funding totals a different amount from the total cost of 5.1
- **THEN** the dossier is saved and the reply reports the difference in 5.4

### Requirement: Risk gravity
For each risk, `write_affaires` SHALL compute the gravity as probability multiplied by impact, both from 1 to 4, for the initial and the residual level. The gravity SHALL be « faible » up to 3, « modéré » up to 6, « élevé » below 12, and « très élevé » from 12.

#### Scenario: Risk rated
- **WHEN** a risk has probability 3 and impact 4
- **THEN** its initial gravity is shown as 12 (« très élevé »)

### Requirement: Dossier written in Word
`write_affaires` SHALL fill the SCT « Dossier d'affaires allégé » template and save `3-dossier-affaires/DA_<yyyymmdd>_<Titre-court>_V<n>.docx`, where n is one more than the highest version already in the folder. It SHALL never overwrite a version.

#### Scenario: Second version
- **WHEN** `write_affaires` runs and `DA_<yyyymmdd>_<Titre-court>_V1.docx` already exists
- **THEN** the tool saves a `_V2.docx` file and the reply gives its link

### Requirement: SCT guide checks
After saving, `write_affaires` SHALL report under « ⚠ À revoir selon le guide du SCT » each point that does not follow the guide: no authorization criterion, not 4 to 8 milestones, no start of execution, no status quo, not exactly one recommended solution, no benefit, no risk, reserves outside 15 % to 20 %, or a split or funding that does not equal the costs. It SHALL also report every figure that is missing, unreadable, misnamed or ignored (1.6, 2.1, 3.2, 4.1, 5.1 to 5.4), every malformed row left out, every field left empty (in one line, so a forgotten section is found at the first version; an empty list means « none »), and every check that could not run because figures are missing.

#### Scenario: Missing cost column
- **WHEN** one cost column of 5.1 is left out
- **THEN** the file is saved, the reply names the row and the column, and says that the checks of 5.1, 5.2 and 5.4 could not be made

#### Scenario: Reserves outside the guide
- **WHEN** the reserves are 25 % of the execution cost before reserves
- **THEN** the file is saved and the reply reports that the reserves are outside 15 % to 20 %

### Requirement: Migration of an older phase-3 board
When a phase-3 board made before these cards is resumed, the plugin SHALL archive its cards `details` and `valider-details`. A done `details` card SHALL carry over as the done step `relecture`, and a done `valider-details` card as the done step `besoins-portee`.

#### Scenario: Old board resumed
- **WHEN** `resume` finds a phase-3 board with a done `details` card
- **THEN** the old card is archived, and `relecture` is shown as done

### Requirement: Review and approval
`read_affaires` SHALL read the dossier d'affaires and the user's Word comments. On « Approuver », the agent SHALL call `create_sourcebook` so the approved dossier joins the notebook, finish the card `approbation`, and call `start_phase` with phase 4; phase 4 has no skill yet. On « Modifier selon mes commentaires dans Word », it SHALL write the next version.

#### Scenario: Approved
- **WHEN** the user chooses « Approuver » for the dossier d'affaires
- **THEN** the card `approbation` is done and `AGENTS.md` shows « Phase courante : 4 · Planification »
