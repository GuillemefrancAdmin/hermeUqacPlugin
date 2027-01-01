# projects-page Specification

## Purpose
The UQAC Projets page of Hermes Desktop: where the user sees every UQAC project at a glance, finds the one that needs them, and follows a project through its LGGRI phases, deliverables and steps.

## Requirements

### Requirement: Page in the Hermes Desktop sidebar
The plugin SHALL add a « UQAC Projets » page to the Hermes Desktop sidebar (route `/uqac-projets`). It SHALL list the UQAC projects of every agent (Hermes projects whose `AGENTS.md` says « Type : UQAC »), once per folder. Everything the user reads on the page SHALL be in French. The page SHALL follow Hermes Desktop's design tokens, so it reads correctly in the light and the dark theme.

#### Scenario: Opening the page
- **WHEN** the user clicks « UQAC Projets » in the sidebar
- **THEN** the page opens on the projects home, in the app's current theme

### Requirement: Projects home
The page SHALL open on a projects home: a header (title, number of projects, number waiting for the user, « Versions et mises à jour », « + Nouveau projet ») and the projects, as one card per project or, when the user chooses « Liste », as a table with one row per project (Projet, Phase, Avancement, En attente, Livrable, Activité, « Reprendre »), or as a portfolio (« Portefeuille »). The choice SHALL be kept between visits. A card SHALL show the project's name, its current phase number and name, a phase stepper, the steps done out of the steps of the current phase, the time of its last activity, and « Reprendre »; the steps done as a ring around the phase's emblem, its next action (the step waiting for the user, else the current step), how many values its latest deliverable leaves « À préciser », and that deliverable. Above the projects, unless a search or a filter is on, « À faire aujourd'hui » SHALL list what waits for the user in every project: a document to read and approve first (« Relire » opens it), then a step waiting (« Répondre »), a request to pass on to the agent, and a last milestone within 14 days; when nothing waits it SHALL say so and give the next step of the last active project. A project with a step « En attente de vous » SHALL be marked on its card or row. A click on a column title « Projet », « Phase » or « Activité » SHALL sort by it.

#### Scenario: Two projects, one waiting
- **GIVEN** « Test DO » in phase 3 with 2 of 8 steps done, and « Ventoux » in phase 1 with a step waiting for the user
- **WHEN** the user opens the page
- **THEN** the header says « 2 projets · 1 en attente de vous », the card of « Ventoux » carries the « En attente de vous » marker, and the card of « Test DO » reads « Phase 3 · Dossier d'affaires » and « 2 / 8 étapes »

#### Scenario: What to do today
- **GIVEN** one project whose dossier d'affaires is ready to approve and another with a step waiting for the user
- **WHEN** the user opens the page
- **THEN** « À faire aujourd'hui » lists both, the dossier first, and « Relire » opens that project on « Relecture »

#### Scenario: No project
- **WHEN** no UQAC project exists
- **THEN** the home shows an empty state explaining how to start one, with « + Nouveau projet »

#### Scenario: New project
- **WHEN** the user clicks « + Nouveau projet »
- **THEN** a chat with the uqac agent opens and receives `/uqac newProject`; when the app cannot open it, the command is copied to the clipboard and the user is told so

### Requirement: Find and sort projects
The home SHALL offer a search field (matching the project's name or folder, accents and case ignored), a filter (Tous, En attente de vous, En cours, Terminés) and a sort (Activité récente, Nom, Phase). The default SHALL be Tous and Activité récente. The page SHALL remember the filter and the sort between visits, not the search text.

#### Scenario: Searching
- **WHEN** the user types « ventou » in the search field
- **THEN** only the projects whose name or folder contains « Ventoux » (any case, any accent) remain

#### Scenario: Only what waits for me
- **WHEN** the user chooses « En attente de vous »
- **THEN** only the projects with a step waiting for the user remain, and an empty result says so with a way back to « Tous »

### Requirement: Project view
Clicking a project's card or row SHALL open its view: a back link « ← Projets », then one header for every page of the project, which scrolls with it. On a sky in the colours of the phase shown and its neighbours: the project's initials, its name, a status badge (En cours, En attente de vous or Projet terminé), its goal with « Écouter le but », a line of facts (promoteur and service, creation date, last activity, latest deliverable with its version and status, each left out until it exists), « Reprendre » (only where the phase's part does not already show it), « Tableau de bord » (filled when it is the page shown) and a « ⋯ » menu with Ouvrir le dossier, Ouvrir the latest deliverable (when one exists), Recommencer la phase and Supprimer. Under the sky, a wave SHALL carry the emblems of phases 1 to 6 (done ✓, waiting for the user !, to come softened), the line full up to the current phase; a click on one opens it, and the phase shown is larger. In a narrow window only the phase shown keeps its name. Under the wave SHALL come the phase shown (the current one on the dashboard): its number, status, name, goal, steps done and, for the current phase, what to do now with its buttons. The dashboard's views other than « Résumé » SHALL leave that part out. The view SHALL open on the dashboard.

#### Scenario: Opening a project
- **WHEN** the user clicks the card of « Test DO »
- **THEN** its dashboard opens, the header shows phases 1 and 2 done, 3 current, 4 to 6 to come, and « Reprendre » sends `/uqac resume <dossier>` to a chat with the uqac agent

#### Scenario: Going back
- **WHEN** the user clicks « ← Projets »
- **THEN** the projects home shows again, with the search, filter and sort as they were

### Requirement: Installation view
The installation is the same for every project, so it SHALL not be in a project's tabs or in « Avancement »: « Versions et mises à jour », at the top of the projects home (also the key `I`), SHALL open it on its own page, with « ← Projets » to go back. The button SHALL carry a dot: green when all is in order, orange when something needs the user, blue while a check or an update runs, grey when the state is not known. The home SHALL show an alert, with « Voir les versions et mises à jour », only for what UQAC projects need: the agent uqac not installed, the UQAC plugin or a plugin it requires missing or turned off in that agent, a new version of the UQAC plugin, Hermes Desktop to restart after an update. Another plugin that the user turned off or that waits for an update SHALL raise no alert.

The page SHALL show the setup of this Hermes: the Hermes version (with its commit and date), Hermes Desktop's version, Python and the Hermes folder; the UQAC plugin's version in every agent that has it, the date it was installed or last updated, and whether Hermes found a newer version; each UQAC agent's version against the one shipped with the plugin; and, for every agent, all its plugins with their version, on or off, the date they were installed or last updated, their update state (« À jour », « Mise à jour disponible », « Non vérifié ») and their source. « Vérifier les mises à jour » SHALL run Hermes's plugin update check in every agent. « Mettre à jour le plugin UQAC » SHALL do what `/uqac update` does, in the background, showing its steps while it runs and its result after. A plugin changed since Hermes's last check SHALL be shown at the commit installed now, never as waiting for the update it just had. When Hermes cannot run the plugin for the active agent (« could not run in this profile's plugin host »), the page SHALL send the request again to the default agent's copy. Only one check or update SHALL run at a time. After an update that changed the plugin, « Redémarrer Hermes Desktop » SHALL be offered, and run only once the user confirms. Data: `GET /setup` (« issues »: the alert's lines); `POST /setup/check`, `/setup/update`, `/setup/restart`.

#### Scenario: Seeing what is installed
- **WHEN** the user clicks « Versions et mises à jour » on the projects home
- **THEN** the view shows Hermes 1.0.2, Hermes Desktop's version, the UQAC plugin at 0.0.51 in « default » and « uqac » with the date of their last update, and every plugin of both agents

#### Scenario: A plugin the user turned off
- **WHEN** the user turns off a plugin that UQAC projects do not need
- **THEN** the dot stays green and the home shows no alert

#### Scenario: SourceBook turned off
- **WHEN** SourceBook is turned off in the agent uqac
- **THEN** the dot is orange and the home says so, with « Voir les versions et mises à jour »

#### Scenario: Updating the UQAC plugin
- **WHEN** a newer version is on GitHub and the user clicks « Mettre à jour le plugin UQAC »
- **THEN** both buttons are disabled, the update's steps show as they happen, the result lists each agent's update, and « Redémarrer Hermes Desktop » appears; nothing restarts until the user confirms it

### Requirement: À faire maintenant
« Résumé » and the view of the current phase SHALL open on the header, in the phase's colour, the one place that tells the current phase: its emblem, number and name, its steps done, and what to do now: the step waiting for the user first, else the current step of the current phase (with its number in the phase), with the agent's next action from the resume note when there is one, « Relire et approuver » when its document is ready to approve, and one « Reprendre » button (« Répondre à l'agent » when the step waits for the user) that opens the chat as the header's does. The view of a phase SHALL open on the same banner with its name, state and goal first; the view of another phase than the current one SHALL have no « Reprendre » there.

#### Scenario: A step waits for the user
- **GIVEN** the current phase has a card « En attente de vous »
- **WHEN** the project view opens
- **THEN** the header, after « À faire maintenant », names that step and its last comment, marked as waiting for the user

### Requirement: Each page says where the user is and what for
Every page of a project SHALL start with what it shows: the project (its name), the phase (« Phase n sur 6 » and its name) or the step (project, phase, « Étape n sur m » and its title). Under it SHALL be the goal, as « But : … », in one or two sentences, with « Écouter le but », which tells it aloud. A document opened from the page SHALL name its project, phase and step.

The goals of the phases and steps SHALL come from `agents/phases.yaml` (`goal`). The project's goal SHALL be the line « But du projet : … » of its AGENTS.md, which the agent writes with `uqac_project` `project_goal` once the fiche d'initiative exists, without asking the user; until then the page SHALL show the fiche's title, or nothing. `resume` SHALL tell the agent when it is missing.

A goal SHALL be recorded the first time it is listened to, with the same voices as the steps' summaries, then kept: with the project (`0Commun/audio/`) for its own, in the plugin's data for those of the phases and steps, which are the same for every project. A new text or another chosen voice SHALL make a new recording. When a stand-in voice speaks, the page SHALL say so and not keep the recording.

#### Scenario: Opening phase 4, the current one
- **WHEN** the user opens the tab of phase 4
- **THEN** the header reads « Phase 4 sur 6 », « Planification », its goal with « Écouter le but », then « À faire maintenant · étape 5 sur 6 » and the step

#### Scenario: Opening a step
- **WHEN** the user opens the card of a step
- **THEN** its header names the project, the phase and the step's number, and says what the step is for

#### Scenario: Project made before goals existed
- **WHEN** the user opens a project whose AGENTS.md has no goal
- **THEN** the page shows the fiche's title as its goal, and the agent writes the goal at the next resume

### Requirement: Dashboard key-figure tiles
The dashboard SHALL open, under the header, with a row of key-figure tiles: steps waiting for the user, values still « À préciser » (a click opens that view), latest deliverable with its version, and the total cost when a dossier gives one.

#### Scenario: Project in phase 1 without a dossier
- **GIVEN** a project in phase 1 with only a fiche d'initiative V2
- **WHEN** its dashboard opens
- **THEN** the tiles show what waits, the values « À préciser » and « Fiche d'initiative V2 », and no cost tile

### Requirement: Dashboard sections
The dashboard SHALL show, in « Résumé » or « Détails », as grouped rows and never a card inside a card: the progress of every phase, who the project is for (from the fiche), the deliverables with version, status, Word comments and « Ouvrir », the dossier's key figures, the SourceBook notebooks and the documents' history. Until its data arrives it SHALL show placeholders shaped like its content.

#### Scenario: Project in phase 3 with a dossier d'affaires
- **GIVEN** a project whose latest dossier d'affaires gives a total cost of 2 664,2 k$
- **WHEN** its dashboard opens
- **THEN** a tile reads « Coût total 2 664,2 k$ » and the deliverables list the dossier d'affaires with its version and an « Ouvrir » action

### Requirement: People concerned, with their responsibilities
The view of phase 1 (« Fiche d'initiative ») SHALL list under its steps, in a compact table « Personnes concernées » at the top of the left column, everyone the project concerns with what they do in it: the fiche's personne promotrice (with the service), mandataire and initiatrice, one entry for a person who has several roles; the groups the fiche says benefit, written « <groupe> — responsabilité : <…> »; and, once a dossier d'affaires exists, its « Parties prenantes à la réalisation du projet » with their roles. A name still « À préciser » SHALL stay in the list, marked « Nom à préciser », and what is only a hypothesis SHALL be marked « À confirmer ». Before the first fiche, the section SHALL say where the list will come from.

#### Scenario: One person with two roles
- **GIVEN** a fiche whose personne promotrice and personne initiatrice are the same person
- **WHEN** the user opens phase 1
- **THEN** that person shows once, with both roles and both responsibilities

### Requirement: Views of the dashboard
Under the header, a project's dashboard SHALL offer five views, the chosen one kept while the app is open: « Résumé » (what to do now in the header, the tiles, the requests to the agent, « Avancement », what waits, the deliverables, the key figures), « À préciser », « Relecture », « Solutions » and « Détails » (« Activité récente », « Résumés audio », the SourceBook card, « Le projet » and « Historique »). « À préciser » SHALL show in its name how many values the latest deliverable still misses.

#### Scenario: Opening a project
- **WHEN** the user opens a project in phase 3 whose dossier d'affaires has 89 unknown values
- **THEN** « Résumé » shows, and the second view is named « À préciser (89) »

### Requirement: Unknown values listed and answered in the page
« À préciser » SHALL list, section by section, every value a deliverable says is « À préciser » or « À attribuer », with where it is read, a filter by kind (Personnes, Dates et durées, Coûts, Efforts, Autres) and a field to answer it. The empty columns of one row SHALL be one entry. A total the plugin computes SHALL NOT be asked. What the user types SHALL be kept on this computer until sent, and removed once sent. « Envoyer à l'agent » SHALL send only the values filled in.

#### Scenario: Two values known
- **WHEN** the user fills in two of the 89 values and clicks « Envoyer à l'agent »
- **THEN** one request with these two values is saved in the project, both fields are empty again, and a chat with the uqac agent opens on the project

### Requirement: Deliverable read, corrected and approved in the page
« Relecture » SHALL show the latest version of each deliverable (headings, text, lists, tables, « À préciser » highlighted), its outline, and what remains to check: unknown values, hypotheses to confirm, unresolved Word comments, and for the dossier d'affaires whether a solution is recommended. The user SHALL be able to write a correction on any passage and send them together. « Approuver V<n> » SHALL ask for a confirmation that names the file and how many values are still unknown. It SHALL be available only when the project's current step is the approval of that deliverable, with no correction waiting to be sent and the document closed in Word; otherwise the page SHALL say why.

#### Scenario: Correction before approval
- **WHEN** the user writes a correction on a passage of the dossier d'affaires V2
- **THEN** « Approuver V2 » is disabled with « Envoyez ou effacez vos corrections d'abord. », and « Envoyer 1 correction » is offered

### Requirement: Changes since the version before, from the page
A deliverable with an earlier version SHALL offer « Changements depuis V<n-1> », in « Livrables » and in « Relecture ». It opens the comparison copy in Word, made then if it is not there (see project-files). « Livrables » SHALL show how many remarks the user left in the copy.

#### Scenario: Version written before the comparison existed
- **WHEN** the user clicks « Changements depuis V1 » of a V2 that has no comparison copy
- **THEN** the copy is made and opens in Word

### Requirement: The page asks, the agent writes
The page SHALL NOT change a deliverable or a step when the user sends values, corrections or an approval. `POST /workspace/{id}/request` SHALL save the request as a Markdown file in the phase's `userreference/`, bound to the deliverable's file name and SHA-256, then the page SHALL open the agent's chat with `/uqac resume <dossier>`. A request about a version that is no longer the latest, or changed since it was read, SHALL be refused. « Résumé » SHALL list the requests the agent has not done yet, with « Transmettre à l'agent », « Lire » and « Retirer ».

#### Scenario: The document changed meanwhile
- **GIVEN** the user reads the dossier d'affaires V2 in the page
- **WHEN** the document is saved again in Word, then the user approves it in the page
- **THEN** the approval is refused, the page says the document changed, and nothing is saved

### Requirement: Solutions compared
« Solutions » SHALL show the solutions of the latest dossier side by side, as the dossier says: one column per solution (the recommended one first, then the fallback), one row per criterion, and the risks with their gravity before and after the measures. When the dossier d'affaires compares no solution yet, the scenarios of the dossier d'opportunité SHALL show. The solutions set aside SHALL be hidden until the user asks for them. The page SHALL add no score of its own.

#### Scenario: Dossier d'affaires with a recommended solution
- **WHEN** the user opens « Solutions » of a project whose dossier recommends S1 and keeps S2 as fallback
- **THEN** the first two columns are S1 « Recommandée » and S2 « Rechange »

### Requirement: Portfolio
The home SHALL offer a third layout, « Portefeuille »: the projects on one time line, one bar per phase from its first to its last activity, today's date, the last milestone written in the latest dossier, and what each project needs (waiting for the user, requests to send, unknown values). A project whose dossier gives no date SHALL read « Échéance à préciser ». In a narrow window each time line SHALL go under its project.

#### Scenario: Milestone in the dossier
- **WHEN** the dossier d'affaires of a project has 2027-03-20 as its last milestone
- **THEN** its line carries a mark at that date and « Dernier jalon : 2027-03-20 »

### Requirement: Alerts when the agent waits
The page's entry in the sidebar SHALL give the number of active projects, those not finished (« UQAC Projets (3) »), and its icon SHALL be a bell while something waits for the user. When a project starts waiting, or when a question of the uqac agent will expire in about 10 minutes, a Windows notification SHALL say so; Hermes shows it only while the user is away from the app. The question's reminder SHALL also show in the app. What already waited when the app started, a question already answered and the questions of other agents SHALL NOT notify.

#### Scenario: Question left open
- **WHEN** a question of the uqac agent, open for 30 minutes at most, has no answer after 20 minutes
- **THEN** the user is told that it expires in about 10 minutes

### Requirement: Activity timeline
The dashboard SHALL show in « Détails » « Activité récente »: the project's events, newest first, each with its date and phase — a step done (with its result), a version of a deliverable written, a question round saved, a file given. It SHALL show the 15 latest events and let the user show more. A project's last activity on the home SHALL be the date of its newest event.

#### Scenario: A step just done
- **WHEN** the agent finishes the step « besoins-portee » of phase 3
- **THEN** within 15 seconds the timeline's first event reads « Étape terminée · Préciser les besoins, la portée… » with phase 3 and the time, and the project's card on the home shows « il y a quelques minutes » or less

### Requirement: Phase view
Each phase of the header SHALL open a view with the phase's status (done, current or to come), for the current phase the agent's resume note, the phase's steps (as a checklist, or as its kanban board in process order with one column per status, the user's choice « Étapes » / « Tableau » kept between visits), and « Recommencer cette phase à zéro » for a started phase. A phase whose board does not exist yet SHALL say how many steps it will get. Reading the page SHALL never create a board. New content SHALL be addable to every phase view as one more section.

#### Scenario: Project in phase 1
- **WHEN** the user opens phase 1 of a project in phase 1
- **THEN** the view shows « En cours » and the steps of its board; phases 2 to 6 show as to come in the header, each saying how many steps it will get

### Requirement: Steps of the phase in its status
The phase view's « Avancement de la phase » card SHALL show every step of the phase in process order as a checklist, each row with its number (✓ when done, ! when waiting for the user), its name, what it does and its state (Terminée, Étape courante, En cours, En revue, En attente de vous or À venir) in the dashboard's colours, the current step highlighted. A started step SHALL show its gate: « Résumé écrit », « Résumé audio » and « Go donné », each checked or not; a done step SHALL show only what it has, then « Go donné ». A phase without a board SHALL show its planned steps as to come. A board not yet moved to agents/phases.yaml's steps SHALL show its old cards merged into the step that replaces them (uqac_kanban.MERGED_CARDS), done when all of them are done. In each step's row the page SHALL show, as one chip per file, the documents the step works from that exist in the project (« inputs » of its card in agents/phases.yaml, globs from the phase folder), its questions-and-answers files (« questions » of its card, and the step-transition log once it holds the step's answer), and the step's written summary (`audio/<NN>-<key>-resume.md`), each opening when clicked, and, from the moment the agent records it (`step_summary`, before the user approves the step), its audio file with « Écouter ». A document SHALL open only from inside the project, and a program SHALL never be started: it is shown selected in Explorer.

#### Scenario: Finished phase 1
- **WHEN** the user opens phase 1 after all its steps are done
- **THEN** the status shows the eight steps, from « 1 · Initialisation du projet » on, each green and « Terminée »

#### Scenario: Documents and audio of a step
- **WHEN** the user looks at step « Questions : besoin » of a finished phase 1
- **THEN** under it are the document review and the « 2-Personnes » questions file, its own « 3-Besoin » questions-and-answers file, and its audio file 05-besoin.mp3 with « Écouter »

#### Scenario: Board not yet moved to the merged first step
- **WHEN** the user opens phase 1 of a project whose board still holds the old cards « Nom du projet et dossier » and « Documents de référence », both done
- **THEN** the first step shows as « 1 · Initialisation du projet », done, with the documents, questions file and audio of the merged step, and the steps after it numbered from 2

### Requirement: The phase's SourceBook in its own card
Each phase view SHALL have its own « SourceBook de la phase » card, right after « Avancement de la phase », showing the phase's own SourceBook notebook (title, with the number of sources beside the card's title) as a link and an « Ouvrir dans SourceBook » button: a click SHALL open Hermes's SourceBook page on that notebook (the page saves its id as SourceBook's active notebook, then navigates to /sourcebook). A phase without a notebook yet SHALL say when it will be created (phase 1: when its first step is accepted; the others: when the phase starts). The web references file SHALL show with its number of pages, a click showing it rendered in Hermes. The project dashboard SHALL have in « Détails » its own « SourceBook du projet » card: the project's notebook (with its number of sources), what it holds, each solution's and each phase's notebook, each opening its notebook in SourceBook when clicked, and an « Ouvrir dans SourceBook » button for the project's notebook; before phase 2 it SHALL say when the project's notebook is made.

#### Scenario: Phase 2 with web references
- **WHEN** the user opens phase 2 after the agent recorded three web pages
- **THEN** the « SourceBook de la phase » card shows the notebook « UQAC · <projet> · 2 · Dossier d'opportunité », « n sources », and « Références web : 3 pages »

#### Scenario: Jump to the phase's notebook
- **WHEN** the user clicks the phase's notebook or « Ouvrir dans SourceBook »
- **THEN** Hermes's SourceBook page opens with that phase's notebook selected

#### Scenario: Phase without its notebook yet
- **WHEN** the user opens phase 1 of a project whose first step is not accepted yet
- **THEN** the « SourceBook de la phase » card says « pas encore de notebook (créé quand la première étape est acceptée) »

#### Scenario: The project's SourceBook card
- **WHEN** the user opens « Détails » in the dashboard of a project in phase 3
- **THEN** « SourceBook du projet » shows, with the project's notebook and its sources, each solution's and phases 1 to 3's notebooks, and « Ouvrir dans SourceBook »

### Requirement: Markdown documents shown in Hermes
A Markdown document of the project (.md, .markdown or .txt) opened from the page SHALL be shown in a window of the page, rendered as HTML with Hermes's Markdown renderer (headings, lists, tables), with its name, its path, when it changed, « Ouvrir dans Windows » and « Fermer ». The page SHALL read it through the backend (GET /workspace/{id}/document) and only inside the project; a file over 2 MB SHALL say to open it in Windows. Any other file SHALL keep opening on this computer.

#### Scenario: Questions and answers of a step
- **WHEN** the user clicks « 20261221_FI_Questions-Reponses_1-Projet.md » under step 1
- **THEN** a window shows it rendered, its rounds as headings and each answer under its question, without leaving Hermes

### Requirement: Deliverables of every phase
The page SHALL treat the Word documents of phases 4 to 6 as those of phases 1 to 3: listed with their versions, status and comparison, read, completed and corrected in « Relecture » and « À préciser », and approved there while the step that approves them is the current one (`valider-charte`, `valider-architecture`, `approbation`, `valider-rapport` or `approbation`, whatever the milestone). The register of decisions SHALL not be approved by itself. A phase's deliverables not written yet SHALL be named.

#### Scenario: The charter to approve
- **WHEN** the charter is written and « Valider la charte et les plans » is the current step
- **THEN** the dashboard offers to read it and « Relecture » can approve it

### Requirement: Audio summaries on the dashboard
The dashboard SHALL have in « Détails » a « Résumés audio » card listing every spoken summary of the project, grouped by phase in step order. Each row SHALL show the step's number and title, its short result (« Étape : »), the transcript (« Résumé : », three lines with « Lire tout » when longer), « Écouter » and when it was recorded. The data SHALL come from `summary.audio` of `GET /workspace/{id}/phases`.

#### Scenario: Project with recordings
- **WHEN** phase 1 of a project has eight steps done with a recording
- **THEN** « Résumés audio » shows « Phase 1 · Fiche d'initiative · 8 étapes » and eight rows, each playable in the page

#### Scenario: No recording yet
- **WHEN** no step has a recording
- **THEN** the card says that each finished step will have one

### Requirement: Every summary at hand in « Avancement »
In the project's « Avancement », each phase that has a summary SHALL show « Résumés » under its stop. It SHALL open, under the line, the phase's own summary first, then each of its steps begun, each with « Lire » (the written summary, rendered in Hermes) and « Écouter » (its recording, played in the page). The furthest phase that has summaries SHALL be open at first; the user's choice, or that they closed it, SHALL be kept while the app is open. A step that has a recording but no written summary SHALL open what the recording says; a step with neither, and a finished phase not yet summed up, SHALL say « Pas encore de résumé ».

#### Scenario: Reading and hearing a step of phase 1
- **WHEN** the user clicks « Résumés » under phase 1, then « Lire » and « Écouter » on step 3
- **THEN** the step's written summary opens in Hermes and its recording plays in the page

#### Scenario: A step closed before written summaries existed
- **WHEN** a finished step has a recording and its transcript only
- **THEN** « Lire » opens the transcript

#### Scenario: Phase not started
- **WHEN** a phase has no summary yet
- **THEN** its stop has no « Résumés »

### Requirement: The steps of a phase on one line
Each phase view SHALL have, across its full width above its two columns, an « Étapes » card that shows the phase's steps as « Avancement » shows the phases: stops on one line in process order, the steps done in the phase's colour with a check mark, the current one ringed, the one waiting for the user marked « ! », the later ones faded, one under the other when the page is narrow. Under each stop SHALL be its state and, once it has them, « Lire » and « Écouter » for its summaries; under the line, those of the whole phase. A click on a stop SHALL open the step's card. A phase not started SHALL show its planned steps, without a click.

#### Scenario: Opening phase 1, finished
- **WHEN** the user opens phase 1 with its eight steps done
- **THEN** « Étapes » shows eight stops with a check mark, each with « Lire » and « Écouter », and « 8 / 8 étapes terminées »

#### Scenario: Phase not started
- **WHEN** the user opens phase 5 before it starts
- **THEN** « Étapes » shows its five planned steps, faded, « À venir »

### Requirement: The summary of a phase
A phase that has a summary (`audio/00-phase.mp3`) SHALL play it from the header (« Écouter la phase »), and « Résumés audio » SHALL list it first in its phase. The deliverable of a finished phase SHALL show « Approuvé par vous » in place of the document's own « Brouillon », which only the STI's system changes. Phase 6 SHALL show as finished once its steps are all done. The banner SHALL NOT show the agent's resume note: a paused step shows the question that waits.

#### Scenario: Finished phase 1
- **WHEN** phase 1 is approved and summed up
- **THEN** the header has « Écouter la phase » and the fiche shows « Approuvée par vous »

### Requirement: Audio summaries in the phase view
A phase's view SHALL NOT have a « Résumés audio » section: each step's recording is in its row of the phase checklist. The kanban cards SHALL NOT carry the player.

#### Scenario: Phase with recordings
- **WHEN** the user opens phase 3 and steps 1 and 2 have a recording
- **THEN** there is no « Résumés audio » section; the rows of steps 1 and 2 in the checklist each show « Écouter »

### Requirement: Spoken summary played in the page
A done step that has a spoken summary SHALL show « Écouter » in « Résumés audio » on the dashboard and in its row of the phase checklist. It SHALL play the recording inside the page with play, pause and its progress; only one recording SHALL play at a time. The player SHALL offer to open the file in Windows. A recording larger than 20 MB SHALL open in Windows instead.

#### Scenario: Listening to a step
- **WHEN** the user clicks « Écouter » on the done step 2 of phase 3
- **THEN** `3-dossier-affaires/audio/02-besoins-portee.mp3` plays in the page and its button turns to « ❚❚ Pause »

#### Scenario: Missing recording
- **WHEN** the recording was deleted after the page loaded and the user clicks « Écouter »
- **THEN** the page says « Pas de résumé audio pour cette étape. » and nothing plays

### Requirement: Keyboard shortcuts
The page SHALL support: `/` or `Ctrl+K` to focus the search (on the home), `Esc` to go back to the projects home, `0` to open the dashboard and `1` to `6` a phase (in a project), `R` to resume the open project, `I` to open the installation (on the home). Shortcuts SHALL do nothing while the user types in a field or a dialog is open, and SHALL be listed in a tooltip of the page header.

#### Scenario: Opening phase 2 from the keyboard
- **WHEN** a project is open and the user presses `2` outside any field
- **THEN** the phase 2 view opens

#### Scenario: Typing in the search
- **WHEN** the search field has the focus and the user types « 2 »
- **THEN** « 2 » is added to the search and no phase opens

### Requirement: Deleting a project from the page
The « ⋯ » menu's « Supprimer » SHALL first list what will be removed, ask the user to type the project's name, then remove the project's kanban boards, its entry in every agent's projects, the chats about this project only, and its folder, and show what was done. A drive, a home folder or the Hermes folder SHALL never be deleted. After deleting, the page SHALL go back to the projects home.

#### Scenario: Confirmed deletion
- **WHEN** the user chooses « Supprimer » for « Test DO » and types « Test DO »
- **THEN** the project is removed, the report lists what was deleted, and the home no longer shows « Test DO »

### Requirement: Board size chosen by the user
The phase board SHALL be drawn at 60 % of Hermes's Kanban size by default. A « Taille du tableau » slider above it SHALL let the user choose from 40 % to 100 % in steps of 5, showing the value, with « Réinitialiser » to go back to 60 %. The choice SHALL be kept in the browser's localStorage and apply to every project and phase.

#### Scenario: Board made larger
- **WHEN** the user moves the slider to 85 % in phase 2 of a project, then opens phase 3 of another project
- **THEN** both boards are drawn at 85 %, and stay so after Hermes Desktop restarts

### Requirement: Interactive phase board
The cards of a phase board SHALL work as on Hermes's Kanban page. A click (or Entrée) SHALL open the card's window: a status menu, actions to copy its id or title, archive it or delete it (after a confirmation), its description (editable), its result, its spoken summary, its comments with a box to add one (author « desktop »), its activity, and the steps before and after it (a click opens that step). A card dragged to another column SHALL take that column's status; « En cours », « En revue » and « Planifiée » SHALL refuse a drop, as Hermes does. Every change SHALL go through `GET/POST /workspace/{id}/card`, `/card/comment` and `/card/delete`, which call Hermes's own kanban routes on that phase's board only, so Hermes's rules apply and its refusals are shown. A step marked done from the page SHALL get the result « Étape marquée terminée à la main dans la page UQAC Projets. ».

#### Scenario: A later step made current too early
- **WHEN** the user drags step 9 « À venir » of phase 2 to « Étape courante » while step 8 is not done
- **THEN** Hermes refuses, the page says « Refusé par Hermes : une étape précédente n'est pas terminée. » and the card stays where it was

#### Scenario: Closing a step by hand
- **WHEN** the user drags the current step to « Terminée »
- **THEN** it is done with the hand-closed result, and the next step becomes « Étape courante »

#### Scenario: Commenting a step
- **WHEN** the user opens a card, types a comment and presses Ctrl+Entrée
- **THEN** the comment shows in the card's window, author « desktop », and the agent reads it when the project is resumed

### Requirement: One dashboard for the project and its phases
The project's dashboard and each phase's view SHALL be built from the same sections, in the same grid, the phase view showing them scoped to its phase:
- the header: the phase, its steps and, for the current one, what to do now;
- the tiles: what waits for the user, its deliverable, and the phase notebook's sources (the project: everything waiting, the values « À préciser », the latest deliverable, the total cost);
- « Avancement »: for the project, the six phases as stops on one line, the phases done in their colour with a check mark, the current one ringed, the later ones faded, one under the other when the page is narrow (a click on a stop opens it); « Avancement de la phase » (its steps) for a phase;
- the SourceBook card: « SourceBook du projet » or « SourceBook de la phase »;
- « En attente de vous », « Activité récente », the deliverables (« Livrable de la phase »), the key figures (shown in the phase whose dossier they come from) and « Historique », each filtered to the phase.
The dashboard SHALL lay its sections out as: the header; the tiles; « Avancement » across the full width (« Étapes » for a phase); the main work in a left column two thirds wide (« Avancement de la phase », « En attente de vous », the deliverables, « Activité récente », « Résumés audio ») and the context in a right column one third wide (the resume note, the SourceBook card, the key figures, « Le projet »), one column when the page is narrow (the project's dashboard splits them between « Résumé » and « Détails »); then « Historique » and « Recommencer cette phase à zéro », folded until the user opens them. « Le projet » SHALL start folded too. A folded card SHALL remember whether the user opened it. The phase view SHALL leave out « Résumés audio » (each step plays its own) and « Le projet ».

#### Scenario: Phase 2 of a project in phase 3
- **WHEN** the user opens phase 2
- **THEN** its tiles, « Avancement de la phase », « SourceBook de la phase », activity, « Livrable de la phase » (the dossier d'opportunité) and history are those of phase 2 only, laid out like the dashboard, its steps shown as a checklist or, with « Tableau », as its kanban board

### Requirement: One visual system
The page SHALL draw every icon from one set of line icons, in the text's colour, never with emoji or text symbols. The states SHALL take their colours from the Hermes theme (done, current, waiting for the user, to come), so the page reads the same in the light and the dark theme. Colour SHALL also mark identity, never replacing the state: each phase SHALL have its own unique emblem — a shape no other phase has, filled with a gradient of its colour, with a white icon (0 · Installation slate circle with a package, 1 · Fiche d'initiative indigo rounded square with a bulb, 2 · Dossier d'opportunité violet hexagon with a compass, 3 · Dossier d'affaires orchid shield with a briefcase, 4 · Planification pink octagon with a calendar, 5 · Réalisation coral diamond with a rocket, 6 · Clôture et bilan gold seal with an award; the six colours follow one another smoothly so that neighbours blend, and the Word documents of phases 1 to 3 take theirs), its number in a pip when large, greyed for the phases to come — shown in « Avancement », the project cards and table, and large in the header; its colour SHALL tint the header, progress bars and main buttons; each project SHALL have a badge of its initials on a colour drawn from its name, the same everywhere; each file SHALL show its type as a small coloured label (DOCX, PDF, MD, XLSX…); each section's title and each tile SHALL carry a tinted icon badge, and the status chips a light fill. A section with nothing to show SHALL say so in a dashed box with an icon and a sentence. Long names SHALL be cut with an ellipsis and shown whole in a tooltip. The cards SHALL stand out from the page by a soft shadow, light on light and dark on dark. Switching tabs or the home's layout SHALL fade the new content in, and progress bars and rings SHALL fill. When a phase was finished since the user last saw the project, the page SHALL celebrate it once for a few seconds, naming the phase and the next one. No animation SHALL run when the system asks for reduced motion: the celebration is then a still card.

#### Scenario: Dark theme
- **WHEN** the user switches Hermes to the dark theme with a project's dashboard open
- **THEN** the phase boxes, chips, checklist and tiles take the dark theme's colours, with no light pastel box left

#### Scenario: A phase is approved
- **WHEN** the agent closes phase 3 while the user looks at the project, or before their next visit
- **THEN** « Phase 3 terminée ! » shows once with « La suite : 4 · Planification », then goes away by itself

#### Scenario: Project list
- **WHEN** the user chooses « Liste » on the home, then clicks « Phase »
- **THEN** the projects show as a table sorted by phase, and the home opens as a table at the next visit

### Requirement: The video of a phase
A finished phase's view SHALL have a « Vidéo de présentation » section with its latest version, length and date, and « Regarder », which opens it in Windows's video player. It SHALL show the state of a rendering under way, the reason of a failure, and « Pas à jour » for an out-of-date video. A phase that is not finished SHALL NOT show the section. In the project's « Avancement », each phase that has a video SHALL show « Regarder la vidéo » under its stop, which opens the latest version, with « Vidéo pas à jour » when it is out of date.

#### Scenario: Watching from the dashboard
- **GIVEN** phases 1 to 3 have a video and phase 4 has none
- **WHEN** the user opens the project's « Tableau de bord »
- **THEN** « Regarder la vidéo » is under phases 1 to 3 only, and a click opens that phase's latest version in Windows's video player

#### Scenario: Watching the video
- **WHEN** the user clicks « Regarder » on finished phase 1
- **THEN** the latest version of its video opens in Windows's video player

#### Scenario: Rendering under way
- **WHEN** the video of phase 2 is being rendered
- **THEN** the section shows the current stage and updates by itself until it is done or failed

### Requirement: Asking for a phase's video from the page
A finished phase SHALL offer « Créer la vidéo », or « Refaire la vidéo » when it has one. The page SHALL open the agent's chat with the request; it SHALL NOT write the scenario itself. While a text waits for approval, it SHALL NOT ask for another one. Without the renderer, it SHALL show `/uqac init video` instead.

#### Scenario: First video asked from the page
- **WHEN** the user clicks « Créer la vidéo » on finished phase 1
- **THEN** the agent's chat opens on this project with the request, and the agent prepares the scenario to approve

#### Scenario: Renderer not installed
- **WHEN** the renderer is not installed
- **THEN** the section says that `/uqac init video` adds it, and has no « Créer la vidéo »

### Requirement: Reading and approving the video's text in the page
The section SHALL show the whole text of the video: what each slide shows, its narration, its picture's subject and its sources. « Approuver et créer la vidéo » SHALL start the rendering of exactly the text shown, and « Demander une correction » SHALL give the user's words to the agent, which corrects the text for a new approval.

#### Scenario: Approved in the page
- **WHEN** the user reads the text of phase 1's video and clicks « Approuver et créer la vidéo »
- **THEN** the rendering starts, and the section shows its progress

#### Scenario: Text changed since it was read
- **WHEN** the agent saves another text while the user reads the first one, and the user approves
- **THEN** nothing is rendered, and the user is asked to read the new text

#### Scenario: Correction asked in the page
- **WHEN** the user asks to remove the prices from slide 3
- **THEN** the agent's chat opens with that request, and the corrected text waits for approval in the page
