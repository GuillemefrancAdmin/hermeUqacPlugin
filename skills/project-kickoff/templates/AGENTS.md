# {{PROJECT_NAME}}

**Type :** {{PROJECT_TYPE}}
**Sujet :** {{SUBJECT}}
**Objectif :** {{GOAL}}
**Dossier :** `{{FOLDER}}`
**Créé le :** {{DATE}}
**Notebook SourceBook :** `{{NOTEBOOK_ID}}`
**Tableau Kanban :** `{{BOARD}}`

## Cadrage

{{CADRAGE}}

## Démarrage du projet

- Si `ANALYSIS.md` n'existe pas dans ce dossier : regarde la carte « Analyse approfondie » du tableau
  `{{BOARD}}`. Prête ou en cours → dis que l'analyse tourne en arrière-plan et ne la refais pas. Absente
  → charge le skill `project-kickoff` et délègue-la (étape A8). Elle ne se fait jamais dans le chat.
- Si `ANALYSIS.md` existe : lis-le au début de chaque nouvelle conversation et travaille à partir de lui.
  Ne refais pas l'analyse sauf si on te le demande (« refais l'analyse »).

## Tâches

Toutes les tâches du projet sont des cartes du tableau Kanban `{{BOARD}}`, avec leur statut à jour
(détail : section « Tasks on the project board » du skill `project-kickoff`). Avec les outils `kanban_*`,
passe toujours `board: "{{BOARD}}"` et `project: "{{BOARD}}"`.

- Tâche prévue → carte créée avec `initial_status: "blocked"` (en attente de mon feu vert) et un
  `assignee` : `researcher` pour la recherche, `default` pour le reste.
  Ne crée jamais une carte « ready » : un worker la lancerait tout seul.
- Tâche demandée dans le chat → l'agent du chat ne la fait pas lui-même : il débloque sa carte (ou la
  crée prête) et un worker l'exécute, puis `kanban_complete` avec le résultat.
- Bloqué ou question pour moi → commentaire sur la carte : la question, puis 2 à 4 choix numérotés
  (le recommandé en premier, suivi de « (recommandé) »), puis « Autre : précisez ». Jamais de question
  sans choix.
- Vérifie le tableau (`kanban_list`) avant de créer une carte, pour éviter les doublons.

## Règles du projet

- Tous les fichiers du projet vont dans ce dossier (ou ses sous-dossiers), jamais ailleurs.
- Noms de dossiers et de fichiers en camelCase, sans accents (`etudeMarche/`, `planDeTest.md`).
  Exceptions gardées telles quelles : `AGENTS.md`, `ANALYSIS.md`, `DECISIONS.md`, `README.md` et les
  fichiers imposés par un outil (`package.json`, `.gitignore`…).
- Les décisions importantes vont dans `DECISIONS.md` (date, décision, raison).
- Pour toute information sur le sujet, cherche d'abord dans le notebook SourceBook du projet
  (`sourcebook_search`, notebook `{{NOTEBOOK_ID}}`) ; ajoute-y les nouvelles sources plutôt que de
  chercher à côté (`sourcebook_deep_research` sur le point précis).
- Cite tes sources pour tout fait externe ; marque `[non vérifié]` ce qui vient de ta mémoire.
- Réponds en français.

## Notes

<!-- Ajoute ici les conventions propres à ce projet. -->
