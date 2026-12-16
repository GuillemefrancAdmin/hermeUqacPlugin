---
name: project-kickoff
description: "New project / nouveau projet: load BEFORE desktop_project. Questions the user first (Cadrage, with grill-me), then creates the folder (D:\\Github\\hermesProject), SourceBook notebook, Kanban board and AGENTS.md, then runs the deep sourced analysis into ANALYSIS.md plus an audio briefing (briefingAudio.mp3). Also for an existing project without folder or ANALYSIS.md."
version: 1.0.0
author: Local setup (2026-12-14)
license: MIT
platforms: [windows, linux, macos]
metadata:
  hermes:
    tags: [Projects, Kickoff, Research, Analysis, Planning]
    category: productivity
    related_skills: [grill-me, grounded-citations, domain-intel, osint-investigation, arxiv, idea-superpowers-suite]
---

# Project Kickoff

Use this skill when the user says things like « nouveau projet », « démarre un projet sur … », « crée le
projet X », « create a (new) project on/about … », « start a project … », in any language, or when you are
working in a project folder whose `AGENTS.md` asks for the kickoff and `ANALYSIS.md` does not exist yet.
**Never call `desktop_project` with `action: "create"` before following part A**: a bare project has no
folder, board, notebook or analysis.

A short request is enough to start: « create a new project on the edison battery » gives the name
(« Edison Battery ») and the subject. Then run step A0 (Cadrage: questions to the user) BEFORE creating
anything, and part A once the user has confirmed (part B is delegated in A8).

**The project already exists** (`desktop_project` `list` shows it, e.g. created earlier without this skill):
reuse it. Do not create a second one. Skip A0. Run part A without step 4: create the folder, notebook,
board, and `AGENTS.md`. Then anchor the folder to the project in the terminal:
`hermes project add-folder <slug> "<folder>" --primary`.
Then delegate part B (step A8).

Two parts: **A. create the project** (only when it does not exist yet), then **B. the deep analysis**.
Answer the user in the language they write in (usually French).

## A. Create the project

0. **Cadrage (questions to the user, with the `grill-me` skill)**. New project only. Skip it, with the
   goal « Comprendre le sujet et décider de la suite », when the user says « sans questions », « juste crée
   le projet » or « pas de questions », or when you run as a Kanban worker.
   **Project type, always asked** (even with « sans questions », then as the only question; not when you
   run as a Kanban worker): « ❓ Q1 — Type de projet : projet UQAC ou projet personnel ? » with the two
   choices « A. Projet UQAC » and « B. Projet personnel », and no recommendation (only the user knows).
   Write it as text, not with `clarify` (`clarify` always marks its first choice as recommended). Skip it only if the request already says « UQAC », « personnel » or « perso ».
   Keep the answer as the type: `UQAC` or `Personnel`. Without an answer, ask again.
   1. Load the skill `software-development/grill-me` with `skill_view` (exactly this name: plain
      `grill-me` is ambiguous here and fails) and follow its round format, with these limits:
      - **No other tool call** during the Cadrage (no search, no file read): ask only about the user's intent.
        Research is part B's job.
      - **No limit on the number of rounds**: keep asking until everything is clear (checklist in 2).
        **At most 5 questions per round**, numbered, in French. **Each question has 2 to 4 answer
        choices**, lettered A to D on their own lines, then « ➡️ Recommandation : B » (the letter of the recommended choice). Never a
        question without choices. The user may answer with letters (« 2B, 3A ») or in their own words.
        Only questions that change the project. Pick from: the real goal
        (what decision or deliverable at the end), what is in and out of scope, who it is for,
        constraints (budget, time, technology, rules), deadline, sources or documents the user already
        has, what a good result looks like.
      - First round: say in one line that you ask a few questions before creating the project, and
        that « vas-y » accepts your recommendations. Q1 is the project type (above).
        « vas-y » never answers the project type.
      - After each round, END YOUR TURN and wait for the answers.
   2. Answers received: check this list. Each point needs a clear answer from the user (« aucune » counts
      as clear): project type (UQAC or Personnel), goal (decision or deliverable at the end), in scope, out of scope, for whom, constraints,
      deadline, expected deliverable, documents or sources already available.
      - A point is still open when it has no answer, a vague answer (« je ne sais pas », « peut-être »,
        « on verra »), or contradicts another answer. Then ask the next round: up to 5 questions on the
        open points, and on new questions the answers raised. Never ask again a point already clear.
      - Every point clear → go to 3.
      « vas-y », « ok », « go », « tes recommandations » = adopt every open recommendation, go to 3.
   3. **Synthesis** (one message, at most 8 lines, in French): « Cadrage » with the type (UQAC or Personnel), the goal, in scope, out of
      scope, constraints, expected deliverable. Ask « On crée le projet ? ». END YOUR TURN.
   4. User confirms → part A with the Cadrage: the goal is the Cadrage goal. Keep the synthesis text for
      steps 6 and 8. User corrects → update the synthesis once, then go on with part A.
   - If the skill cannot be loaded, do not search for another one: ask the same rounds with the same limits.

1. **Take the minimum from the request and the Cadrage**:
   - project name (from the request);
   - the subject, and the goal (from the Cadrage; default: « Comprendre le sujet et décider de la suite »);
   - the folder: **default `D:\Github\hermesProject\<folderName>`**, where `folderName` is the name in
     **camelCase** (accents removed, first word lowercase, each next word capitalised, no spaces or
     symbols: « Batterie Edison » → `batterieEdison`, « Étude marché: vélos » → `etudeMarcheVelos`, « LimaWorkflow » → `limaWorkflow`).
     Do not ask for it: state it in your reply (« Dossier : D:\Github\hermesProject\<folderName> ») and
     use another path only if the user gives one.
   - Two different names: the **folder** is camelCase; the project/board **slug** stays kebab-case
     (`batterie-edison`), because Hermes requires kebab-case slugs.
2. **Create the folder** with the terminal (`mkdir -p "D:/Github/hermesProject/<folderName>"`; forward
   slashes are fine on Windows). If the folder already exists and is not empty, say so and ask before writing
   anything in it.
3. **Create the project's SourceBook notebook** (one per project, it holds every source of the subject):
   `python "${HERMES_HOME}/skills/productivity/project-kickoff/scripts/new_notebook.py" "<project name>"`
   It prints `{"id": "nb_…", "created": true|false}` (an existing notebook with the same title is reused).
   Keep that id: it goes into `AGENTS.md` and every SourceBook call. If the script fails, continue
   without SourceBook and say so (part B then uses the fallback research).
4. **Create the project** with `desktop_project` (`action: "create"`, `name`, `path` = the folder) and
   keep the returned `slug`. Outside the desktop app (CLI, messaging) the tool is missing: run
   `hermes project create "<name>" "<folder>"` in the terminal instead (it prints the slug).
5. **Create the project's Kanban board** (one board per project, slug = the project slug), in the terminal:
   `hermes kanban boards create <slug> --name "<name>" --default-workdir "<folder>"` then
   `hermes project bind-board <slug> <slug>`. If the board already exists, just bind it.
   **Then check the folder is attached**: `hermes project show <slug>` must print `primary: <folder>`
   and list the folder under `folders:`. If not, run `hermes project add-folder <slug> "<folder>" --primary`
   and check again. Never go on with a project that has no folder.
6. **Write `AGENTS.md`** in the folder: read `templates/AGENTS.md` from this skill's folder
   (`${HERMES_HOME}/skills/productivity/project-kickoff/templates/AGENTS.md`), replace every `{{…}}`
   placeholder (`{{BOARD}}` = the slug; `{{CADRAGE}}` = the A0 synthesis as a short list, or « Aucun
   cadrage » if A0 was skipped; `{{PROJECT_TYPE}}` = `UQAC` or `Personnel`, « non précisé » if unknown), and
   write it with the file tool. Do not overwrite an existing
   `AGENTS.md`: if one exists, append the missing sections only (« Démarrage du projet », « Tâches »).
   - Hermes asks the user to approve every write to `AGENTS.md` (security gate). Just BEFORE the write,
     say in the chat: « J'écris AGENTS.md : approuve la demande qui s'affiche. » Write it in its own
     step (no other tool call in the same batch), so the approval prompt is visible.
   - If the write is refused or the approval times out: do NOT retry and do NOT write it another way
     (terminal, other file name). Continue the kickoff without it, and at the end tell the user:
     « AGENTS.md n'a pas été écrit (approbation non donnée) : dis-moi « écris AGENTS.md » pour réessayer. »
7. **Move this chat into the project**: `desktop_project` with `action: "switch"` and the slug.
   The move happens when this turn ends (`moved: "pending"`): until then keep using **absolute paths**.
   (CLI: `hermes project use <slug>`.)
8. **Delegate the analysis to a background worker** (never run part B in this chat, even if asked « fais
   l'analyse ici »), unless the user said « juste crée le projet ». The kickoff request is the user's go-ahead, so this
   card is the one exception to the « planned = blocked » rule. Create it with the script, in the
   terminal (NOT with a long `kanban_create` call, which the local model garbles), one call, short values:
   `python "${HERMES_HOME}/skills/productivity/project-kickoff/scripts/delegate_analysis.py" --slug <slug>
   --folder "<folder>" --notebook <nb_id> --name "<name>" --subject "<subject>" --goal "<goal>"
   --brief "<Cadrage in one line, no line breaks, at most 400 characters>"`
   (the Cadrage starts with « Type : UQAC » or « Type : Personnel »; with no Cadrage, pass only
   `--brief "Type : <type>"`; leave `--brief` out if the type is unknown). It prints `{"ok": true, "id": "t_…", "status": "ready", "assignee": "researcher"}` (card assigned to the
   researcher agent, workspace = the folder, skill project-kickoff, 2 h max; re-running it does not
   duplicate the card). If it prints `"ok": false`, show the output to the user; do not retry more than once.
9. **Reply and stop**: folder, notebook, board, and « L'analyse approfondie tourne en arrière-plan
   (carte Analyse approfondie du tableau <name>) : ANALYSIS.md et briefingAudio.mp3 arriveront dans le
   dossier ; tu seras prévenu à la fin. » End the turn: no research in this chat.

## Tasks on the project board (always, during and after the kickoff)

Every task of a project is a card on the project's board, so the user sees its status in the Kanban view.
Mode **tracker**: the user decides what runs in the background. Always pass `board: "<slug>"` and
`project: "<slug>"` to the `kanban_*` tools (or `--board <slug>` / `--project <slug>` in the terminal).

- **Planned task** (a next step, an idea, something the user asks to note): `kanban_create` with
  `initial_status: "blocked"`, a clear `title`, and a `body` with the goal, inputs and expected result,
  ending with « En attente du feu vert : débloque la tâche pour la lancer en arrière-plan, ou demande-la
  dans le chat. » Never create a planned task without `initial_status: "blocked"`: a ready task is
  picked up by a background worker within a minute.
- **Task asked for in the chat** (the user wants it done now): the chat agent never does it itself.
  Find its card (`kanban_list`) and `kanban_unblock` it, or create it ready (no `initial_status`) with the
  right assignee; a background worker runs it and the board shows its status. When the worker finishes,
  it `kanban_complete`s the card with a `result` saying what was produced and where (file paths).
  One card per real task, not per message.
- **Stuck or waiting for the user**: `kanban_comment` with the question followed by 2 to 4 numbered
  choices (recommended first, marked « (recommandé) ») and « Autre : précisez »; the card stays blocked.
- **User starts a card in the background**: they unblock it (Kanban view or
  `hermes kanban --board <slug> unblock <id>`); a worker then shows it as running, then done or review.
- **Always set `assignee`**, or the card can never run even once unblocked: `"researcher"` for research,
  sources, analysis, comparisons, briefings; `"default"` for everything else (writing, code, files).
- Before creating a card, `kanban_list` the board to avoid duplicates (or pass an `idempotency_key`).
- Board missing (old project): create and bind it as in step A5 before adding cards.

## B. Deep analysis → `<folder>/ANALYSIS.md`

Part B is normally run by the **Kanban worker** of the « Analyse approfondie » card (see A8). If you are
in a chat instead, never run it, even if the user asks « fais l'analyse ici »: check the board
(`kanban_list`); if the card is ready or running, say the analysis is in progress; if there is no card,
create it as in A8.

**As the worker**: your card is the « Analyse approfondie » card. Step 6 closes YOUR card with
`kanban_complete` (the result is what the user is notified with: summary, questions for the user, paths
of ANALYSIS.md and briefingAudio.mp3, number of next-step cards). Use absolute paths under the project
folder.

If `ANALYSIS.md` already exists, do NOT redo it: read it, summarise it in 5 lines, and ask what to do next.
To refresh an analysis the user deletes or renames the file (or explicitly asks « refais l'analyse »).

Work in this order and keep to the limits; the local model loops when a step has no end.

1. **Frame** (no tools): read the Cadrage (section « Cadrage » of the folder's `AGENTS.md`, or the
   « Cadrage : » line of your card body). Restate the subject, the goal, and 5–8 key questions the
   analysis must answer: they cover the Cadrage's goal and expected deliverable and stay inside its scope
   (nothing from « hors périmètre »). No Cadrage: frame from the subject and the goal.
2. **Local material**: list the folder (and sub-folders, depth 2). Read the README / docs / notes that
   exist (at most 10 files, skim long ones). Note what they already establish.
3. **Gather the subject information with SourceBook** (the project notebook id is in `AGENTS.md`,
   line « Notebook SourceBook », or comes from step A3):
   1. `sourcebook_deep_research` with `notebook` = the id, `topic` = subject + goal written as one precise
      research question (in the subject's main language), `depth: "standard"` (`"deep"` only if the user
      asked for a very thorough study), `auto_brief: true`. It searches the web (SearXNG), fetches pages
      (Keenable), ingests and de-duplicates them into the notebook and writes a cited Research Briefing.
      Call it ONCE; it takes a few minutes. If it returns a timeout error, do NOT call it again: the
      research keeps ingesting into the notebook in the background. Go on with step 2 (`sourcebook_search`
      works on what is already ingested); search again a few minutes later if results are thin.
   2. Answer each key question from step 1 with `sourcebook_search` (`notebook` = the id, `mode: "hybrid"`;
      `"exact"` for a precise term or number). Use the returned chunk/source citations, never memory.
   3. Gaps only: if key questions remain unanswered, ONE second `sourcebook_deep_research` call on the
      missing points (narrower topic, `depth: "quick"`). Then STOP gathering.
   4. Specialised sources when they fit: `arxiv` for scientific subjects, `domain-intel` for
      companies/domains, `osint-investigation` only for people/organisations and only if the user asked.
   - **Fallback** (SourceBook tools missing or failing twice): `web_search` + `web_extract`, at most
     2 passes and 15 sources, and say in ANALYSIS.md that SourceBook was not used.
   - Optionally save the finished summary in the notebook with `sourcebook_save_note`
     (title « Analyse initiale »), so the notebook and `ANALYSIS.md` stay in step.
   5. **Audio briefing — as soon as gathering is finished** (always, unless SourceBook was not used or
      the user said « pas d'audio »):
      - On the board, create the card « Briefing audio » (`initial_status: "blocked"`) and comment
        « En cours (carte Analyse approfondie) ».
      - `sourcebook_studio` with `notebook` = the id, `kind: "audio"`, `style: "brief"`,
        `duration: "medium"` (about 5 minutes; `"long"` only if the user asked for a long one),
        `language: "French"` (always, unless the user asked for another language), `focus` = the subject + the goal in one sentence.
        Call it ONCE: it writes a 2-host script from the notebook sources and voices it with Hermes's
        text-to-speech; it can take several minutes. Do not call `text_to_speech` yourself.
      - The result has the artifact `id` (`a_…`). Copy the MP3 into the project folder in the terminal:
        `cp "${HERMES_HOME}/plugin-data/sourcebook/notebooks/<nb_id>/artifacts/<a_id>/overview.mp3"
        "<folder>/briefingAudio.mp3"` (if `overview.mp3` is missing, use the `*.mp3` in that folder).
      - Success: `kanban_complete` the card with the MP3 path. Failure (error, no MP3): `kanban_comment`
        the error, leave the card blocked, say so in your reply, and continue: the audio must never
        stop the written analysis.
4. **Write `ANALYSIS.md`** with the file tool (absolute path), **in French** (section titles too, exactly as listed; even when every source is in English), sections:
   1. `# Analyse — <name>` + date, subject, goal
   2. `## Résumé` — 8–12 lines a busy reader can stop after
   3. `## Contexte et état de l'art` — what exists, how it works, key numbers (each with a source `[n]`)
   4. `## Acteurs / solutions existantes` — table: name, what it does, strengths, limits, source
   5. `## Contraintes` — technical, legal/regulatory, budget, time, skills
   6. `## Risques` — table: risk, likelihood, impact, mitigation
   7. `## Inconnues et hypothèses` — what could not be verified; mark model knowledge `[non vérifié]`
   8. `## Questions pour l'utilisateur` — 3–7 decisions only the user can take; each question followed
      by 2 to 4 numbered choices, the recommended one first and marked « (recommandé) »
   9. `## Prochaines étapes proposées` — 5–10 concrete steps, first one small
   10. `## Sources` — numbered list `[n] title — URL (consulted YYYY-MM-DD)`, built from the SourceBook
       sources actually cited, plus a line « Notebook SourceBook : <nb_id> ».
       **URLs come from SourceBook, never from new web searches**: run once
       `python "${HERMES_HOME}/skills/productivity/project-kickoff/scripts/list_sources.py" <nb_id>`
       (prints `s_id | title | url` for every source) and map the `s_…` ids cited in your search results
       to those lines. Do not `web_search` a source's title to find its link, and do not run
       `sourcebook_search` in `exhaustive` mode to list sources (huge output). A source without URL
       (imported file or text) is cited by its title only.
5. **Check before finishing** (once, no loop): every `[n]` in the text exists in Sources; no URL appears
   that was not actually searched or extracted in this session; numbers without a source are marked
   `[non vérifié]`. Fix what fails, then stop. Do not run `sources.py verify --strict`.
6. **Board, in this order**:
   a. FIRST create one **planned card** (`initial_status: "blocked"`, assignee `researcher` for research,
      `default` otherwise, `workspace_kind: "dir"` + the project folder) per « Prochaine étape proposée »,
      titled in French with the step, body = what to do and why (cite the ANALYSIS.md section). Link them
      in order with `kanban_link` only when a step really needs the previous one.
   a2. **UQAC project only** (« Type : UQAC » in `AGENTS.md` or in your card body): also create the
      planned card « Rédiger le dossier d'opportunité (DO) » (`initial_status: "blocked"`, assignee
      `default`, `workspace_kind: "dir"` + the project folder; `kanban_list` first, do not duplicate it).
      Body, in French, at most 6 lines:
      « Rédiger le dossier d'opportunité (DO) du projet à partir de ANALYSIS.md et du Cadrage (AGENTS.md).
      Utilise l'agent spécialiste DO produit par le projet agentSpecialisteDo
      (D:/Github/hermesProject/agentSpecialisteDo : le skill ou le profil qu'il fournit).
      S'il n'est pas encore disponible : kanban_comment « Agent spécialiste DO pas encore disponible »,
      kanban_block la carte, et ne rédige pas le DO sans lui.
      En attente du feu vert : débloque la tâche pour la lancer en arrière-plan. »
      Count it with the next-step cards. Personal project (« Type : Personnel ») or no type: no DO card.
   b. THEN, last action of the mission, `kanban_complete` the « Analyse approfondie » card (result: path of
      `ANALYSIS.md`, number of sources, notebook id, number of cards created). Never complete before (a).

## Rules

- **Names in camelCase**: every folder and file you create in a project is named in camelCase
  (`etudeMarche/`, `planDeTest.md`, `comparatifFournisseurs.xlsx`), accents removed, extension unchanged.
  Exceptions, kept as is because tools look for them by name: `AGENTS.md`, `ANALYSIS.md`,
  `DECISIONS.md`, `README.md`, and files a framework requires (`package.json`, `.gitignore`, …).
- Never fabricate sources, quotes, numbers or URLs. « Je n'ai pas trouvé » is a valid finding.
- Do not start building anything (code, documents) during the kickoff: the analysis ends with questions.
- The kickoff's analysis always runs in the background (A8). Other cards stay blocked until the user
  gives the go-ahead (unblocking in the Kanban view, or « lance-la » in a chat: then `kanban_unblock`).
- The chat agent only routes: it never runs a card's work itself (« Délégation » in its SOUL.md).
- Product/app ideas that need a spec rather than a study: after the analysis, suggest the
  `idea-superpowers-suite` skill as the next step.
