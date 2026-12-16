# project-analysis Specification

## Purpose
The deep analysis of a new project, run by the researcher as the Kanban worker of the « Analyse approfondie » card: sourced research in the project's SourceBook notebook, a French `ANALYSIS.md`, a French audio briefing, and next-step cards. Implemented by part B of `skills/project-kickoff/SKILL.md` and `scripts/list_sources.py`.

## Requirements

### Requirement: Runs in the background, once
The analysis SHALL run as the « Analyse approfondie » card's worker, never in a chat, even when the user asks « fais l'analyse ici ». If `ANALYSIS.md` already exists it SHALL NOT be redone unless the user deletes it or asks « refais l'analyse ».

#### Scenario: Analysis exists
- **WHEN** a worker starts and `ANALYSIS.md` exists in the folder
- **THEN** it summarises the file in 5 lines and asks what to do next instead of researching

#### Scenario: User asks for the analysis in the chat
- **WHEN** the user says « fais l'analyse ici »
- **THEN** the chat agent checks the board and creates or points to the « Analyse approfondie » card instead of researching

### Requirement: Bounded research in SourceBook
Research SHALL go through the project notebook: one `sourcebook_deep_research` call (depth standard), `sourcebook_search` for each key question, and at most one narrower gap-filling call, then stop. A timed-out deep research SHALL NOT be called again. Without SourceBook, the fallback SHALL be at most 2 passes and 15 web sources, stated in ANALYSIS.md.

#### Scenario: Deep research times out
- **WHEN** `sourcebook_deep_research` returns a timeout
- **THEN** the worker does not call it again and continues with `sourcebook_search` on what was ingested

### Requirement: French ANALYSIS.md with fixed sections
`ANALYSIS.md` SHALL be written in French, even when all sources are in English, with these sections in order: title with date, subject and goal; Résumé; Contexte et état de l'art; Acteurs / solutions existantes (table); Contraintes; Risques (table); Inconnues et hypothèses; Questions pour l'utilisateur; Prochaines étapes proposées; Sources.

#### Scenario: English sources
- **WHEN** every source found is in English
- **THEN** ANALYSIS.md, including its section titles, is in French and the sources are cited as they are

### Requirement: Real sources only
Every `[n]` SHALL exist in Sources, and source URLs SHALL come from `list_sources.py <notebook id>`, never from new web searches. Facts from model memory SHALL be marked `[non vérifié]`. Sources, quotes, numbers and URLs SHALL never be invented.

#### Scenario: Building the source list
- **WHEN** the worker writes the Sources section
- **THEN** it runs `list_sources.py` once and maps the cited `s_…` ids to their title and URL

### Requirement: French audio briefing
After gathering, unless SourceBook was not used or the user said « pas d'audio », the worker SHALL produce one audio briefing with `sourcebook_studio` (kind audio, style brief, duration medium, language French) and copy it to `<folder>/briefingAudio.mp3`. An audio failure SHALL be reported on its card and SHALL NOT stop the written analysis.

#### Scenario: Audio fails
- **WHEN** the studio returns an error or no MP3
- **THEN** the « Briefing audio » card gets the error as a comment and stays blocked, and ANALYSIS.md is still written

### Requirement: Next steps before completion
The worker SHALL first create one blocked card per « Prochaine étape proposée » (French title, assignee set, workspace = the folder), and only then, as its last action, complete the « Analyse approfondie » card with the ANALYSIS.md path, number of sources, notebook id and number of cards created.

#### Scenario: Analysis finished
- **WHEN** ANALYSIS.md has been checked
- **THEN** the next-step cards exist on the board before the analysis card is marked done

### Requirement: Framing from the Cadrage
Before gathering, the worker SHALL read the project's Cadrage (the « Cadrage » section of AGENTS.md, or the Cadrage line of the card body) and SHALL take its goal, scope and constraints as the analysis frame: the 5–8 key questions SHALL cover the Cadrage's goal and expected deliverable and SHALL stay inside its scope. Without a Cadrage, it SHALL frame from the subject and goal.

#### Scenario: Project with a Cadrage
- **WHEN** AGENTS.md has a « Cadrage » section saying the analysis must compare three suppliers
- **THEN** the key questions include the supplier comparison and ANALYSIS.md answers it

### Requirement: DO card for UQAC projects
When the project type is UQAC (AGENTS.md header or the card body), the analysis worker SHALL create, before completing its card, one blocked card « Rédiger le dossier d'opportunité (DO) » (assignee `default`, workspace = the project folder, no duplicate). Personal projects SHALL get no DO card.

Open question: the DO specialist agent is not built yet; once it is, the card should name its skill or profile and use it as assignee.

#### Scenario: UQAC project analysed
- **WHEN** the analysis of a UQAC project is finished
- **THEN** a blocked « Rédiger le dossier d'opportunité (DO) » card is on the board before the analysis card is marked done

#### Scenario: Personal project analysed
- **WHEN** the analysis of a personal project is finished
- **THEN** no DO card is created

### Requirement: DO card uses the DO specialist agent
The DO card's body SHALL tell the worker to write the DO from ANALYSIS.md and the Cadrage with the DO specialist agent of the `agentSpecialisteDo` project, and to comment and block the card if that agent is not available.

#### Scenario: DO agent missing
- **WHEN** the user unblocks the DO card before the DO specialist agent exists
- **THEN** the worker comments « Agent spécialiste DO pas encore disponible » and blocks the card without writing a DO
