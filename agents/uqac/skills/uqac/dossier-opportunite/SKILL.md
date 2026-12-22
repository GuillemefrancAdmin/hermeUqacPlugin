---
name: dossier-opportunite
description: "Rédiger le dossier d'opportunité d'un projet UQAC (phase 2 du processus LGGRI, gabarit « Dossier d'opportunité allégé » du Secrétariat du Conseil du trésor), en document Word, à partir de la fiche d'initiative approuvée, d'une analyse de faisabilité et d'alignement, des options de solution et des rondes grill-me."
version: 0.1.0
author: "GuillemefrancAdmin"
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [uqac, lggri, dossier-opportunite, gestion-de-projet, redaction, sct]
    related_skills: [fiche-initiative, grill-me]
---

# Dossier d'opportunité UQAC

Mène l'usager de la fiche d'initiative approuvée jusqu'au dossier d'opportunité : le document qui permet de
décider s'il vaut la peine de lancer la **phase de planification** du projet. Il suit le gabarit « Dossier
d'opportunité allégé » du Secrétariat du Conseil du trésor (SCT), 15 pages au plus :

1. Description des besoins d'affaires (contexte, critères d'autorisation, problématique, besoins, situation
   souhaitée, portée) ;
2. Solutions possibles (initiatives comparables, scénarios retenus pour analyse) ;
3. Échéancier, budget et bénéfices du projet ;
4. La phase de planification (jalons, efforts, budget, répartition annuelle).

C'est la phase 2 ; la précédente est la fiche d'initiative, la suivante le dossier d'affaires.

## Quand l'utiliser

- La fiche d'initiative vient d'être approuvée et l'usager a choisi « Lancer le dossier d'opportunité ».
- `/uqac resume` sur un projet dont la « Phase courante » est « 2 · Dossier d'opportunité ».
- L'usager demande de rédiger, compléter ou réviser le dossier d'opportunité.

Si la phase 2 n'est pas commencée (pas de tableau kanban de la phase 2), la fiche doit d'abord être approuvée :
propose de terminer la phase 1.

## Le tableau kanban de la phase : une carte par étape

`start_phase` (phase 2) a créé le tableau ; les cartes suivent les étapes de ce skill. Termine chaque carte avec
`uqac_project` `{"action": "card_done", "project": <dossier>, "phase": 2, "card": <clé>, "summary": <une ligne>}`.

| Ordre | Clé | Étape | Terminée quand |
|---|---|---|---|
| 1 | `faisabilite` | 1. Analyser | L'analyse de faisabilité et d'alignement est écrite. |
| 2 | `valider-analyse` | 2. Valider l'analyse | Chaque point de l'analyse a une réponse de l'usager ou est « À préciser ». |
| 3 | `options` | 3. Proposer les options | Les initiatives comparables et les scénarios sont proposés. |
| 4 | `evaluer-options` | 4. Évaluer les options et chiffrer | Scénarios retenus, échéancier, budget, jalons et efforts sont décidés. |
| 5 | `redaction` | 5. Rédiger | Le dossier est enregistré en Word (`write_dossier`). |
| 6 | `approbation` | 6. Faire relire et approuver | L'usager a choisi « Approuver » ou « Modifier ». |

Pendant une relecture dans Word : `card_wait`, puis `card_start` au retour. Une révision ajoute ses cartes comme
dans la fiche d'initiative (`revision-v<n+1>`, `approbation-v<n+1>`).

## 1. Analyser la faisabilité et l'alignement (carte `faisabilite`)

**Aucune question avant que tout soit relu.**

1. Relis **toute** la phase 1 : la dernière fiche (`read_fiche`, phase 1), la revue des documents
   (`1-fiche-initiative/userreference/<AAAAMMJJ>_FI_Revue-documents.md`) et chaque fichier de questions et
   réponses de `1-fiche-initiative/userreference/`. Ce qui y est établi ne se redemande jamais.
2. Demande avec `clarify` s'il y a de **nouveaux documents** pour cette phase (soumissions, devis, inventaire,
   rapports, contrats, offres de fournisseurs, études) : choix exactement [« Parcourir… (un fichier) »,
   « Parcourir… (un dossier) », « Coller du texte », « Aucun document »] ; `pick_file` / `pick_folder` avec
   `"phase": 2` les copient dans `2-dossier-opportunite/userfileinput/`. Répète jusqu'à « C'est tout ».
   Lis chaque document en entier (`list_references`, phase 2) avant d'aller plus loin.
3. Lis les références de l'UQAC quand elles sont utiles et accessibles : le notebook SourceBook du projet,
   Memory Wiki (décisions passées, systèmes en place), et le guide LGGRI si l'usager l'a fourni.
4. Écris l'analyse dans `2-dossier-opportunite/userreference/<AAAAMMJJ>_DO_Analyse.md` :

   ```markdown
   # Dossier d'opportunité : analyse de faisabilité et d'alignement

   Projet : <nom>  ·  Fiche de départ : <FI_…_V<n>.docx>

   ## Ce qui est établi (fiche et documents)
   - <section du DO> : <fait> (<source>)

   ## Alignement
   - Plan stratégique de l'UQAC et orientations gouvernementales : <lien, ou « À préciser »>
   - Critères d'autorisation (1.2) : loi · bénéfices · désuétude — <ton hypothèse pour chacun, et pourquoi>

   ## Faisabilité (premier regard)
   - Technique, données et sécurité (renseignements personnels → EFVP), capacité de l'équipe, calendrier
     universitaire, dépendances : <constat ou « À préciser »>

   ## Ce qui manque pour le dossier
   - <section> : <ce qui manque> → <la question à poser>
   ```

   Chaque fait cite sa source ; une déduction est marquée « (déduit) » ; un fait de ta mémoire « [non vérifié] ».
5. Montre l'analyse en quelques lignes (établi, alignement, ce qui manque) et donne son chemin.

## 2. Valider l'analyse (carte `valider-analyse`)

Charge le skill `grill-me` et pose des rondes `clarify` (au plus 5 questions par formulaire, ta recommandation
en premier choix), en partant de « Ce qui manque ». Thèmes et fichiers (`2-dossier-opportunite/userreference/`) :

| Thème | Fichier | Ce qu'il faut établir |
|---|---|---|
| 1-Contexte | `<AAAAMMJJ>_DO_Questions-Reponses_1-Contexte.md` | Lien avec la mission et le plan stratégique ; nature et sensibilité des données ; critères d'autorisation (au moins un « Oui », justifié) ; systèmes actuels touchés. |
| 2-Besoins | `<AAAAMMJJ>_DO_Questions-Reponses_2-Besoins.md` | Problèmes et conséquences ; besoins par client, employé, organisation (dont sécurité et renseignements personnels) ; clientèle cible chiffrée ; comment les besoins ont été établis. |
| 3-Portee | `<AAAAMMJJ>_DO_Questions-Reponses_3-Portee.md` | Situation souhaitée sans solution ; inclus ; exclus ; migration de données, retrait de systèmes ; dépendances et tiers ; découpage si le projet est grand. |

Mêmes règles que la fiche d'initiative : jamais de question de confirmation ; chaque question apporte un fait
(un chiffre, un nom de système, une date) ; « vas-y » adopte tes recommandations ; enchaîne les rondes sans
demander s'il en faut une autre. Enregistre chaque ronde tout de suite (même format que la phase 1 :
« ## Ronde n (JJ/MM/AAAA) », « ### Qn — question », Section du DO, Recommandation, Réponse), en ajoutant à la fin
du fichier avec `execute_code` (`open(chemin, "a", encoding="utf-8")`). Mets à jour l'analyse (section « Ce qui
manque ») et la note de reprise (`save_state`) après chaque ronde.

## 3. Proposer les options (carte `options`)

1. **Initiatives comparables (2.1)** : des projets semblables d'autres universités ou organismes publics
   québécois, avec le potentiel de mutualisation (un service commun, une solution partagée entre universités).
   Cherche-les si tu as un outil de recherche ; cite la source. Sans source, marque « [non vérifié] » et ne
   donne ni coût ni durée.
2. **Scénarios (2.2)** : toutes les options envisageables, y compris celles à écarter, avec une ligne de
   description et ta recommandation (retenu pour analyse ou non, et pourquoi). Toujours le **statu quo**,
   comme référence. Options du guide du SCT : modernisation de l'existant ; réutilisation d'une solution d'un
   autre organisme public ; service commun gouvernemental ; développement sur mesure ; acquisition d'une
   solution du marché ; logiciel libre ; solution infonuagique ; collaboration interorganisme ; hybride.
3. Écris-les dans `<AAAAMMJJ>_DO_Options.md` (même dossier) et montre-les dans un tableau : scénario,
   description, ta recommandation.

À ce stade, **aucune solution n'est choisie** : on retient les scénarios qui seront analysés à la planification.

## 4. Évaluer les options et chiffrer (carte `evaluer-options`)

Rondes `clarify` sur les thèmes suivants (fichiers `<AAAAMMJJ>_DO_Questions-Reponses_<thème>.md`) :

| Thème | Ce qu'il faut décider |
|---|---|
| 4-Options | Pour chaque scénario : retenu pour analyse, ou écarté et pourquoi. Les initiatives comparables à garder. |
| 5-Echeancier-Budget | Durée de la planification (mois) ; fourchette de durée de l'exécution (mois, selon le scénario le plus long) ; fourchette de coût de l'exécution (k$) ; bénéfices attendus. |
| 6-Planification | Début de la planification (mois, année) ; 2 à 4 jalons stratégiques avec dates ; efforts en jours-personnes (mise en œuvre, gestion de projet, gestion des risques ; internes et externes) ; budget en k$ par catégorie (rémunération, ressources externes, impartition, acquisition) et réserves (aléas, imprévus) avec leur justification ; répartition par année financière et par contributeur ; ce qui est capitalisable. |

- Les montants et les durées viennent de l'usager, des documents (soumissions, devis) ou d'une initiative
  comparable citée. Propose des ordres de grandeur comme choix (« 50 à 100 jours-personnes »), jamais un chiffre
  présenté comme un fait. Un montant inconnu reste « À préciser ».
- Donne seulement les parts : l'outil calcule les totaux, les sous-totaux, les pourcentages, la durée globale et
  le coût total. La répartition annuelle doit égaler le budget de la planification : l'outil le vérifie.
- L'année financière de l'UQAC va du 1er mai au 30 avril (ex. « 2027-2028 » couvre mai 2027 à avril 2028).

## 5. Rédiger (carte `redaction`)

1. Lis le gabarit `templates/dossier-opportunite.md` (dans le profil uqac, sous
   `plugins/uqac-project-management/agents/uqac/templates/`) : il décrit chaque champ et ses consignes.
2. Appelle `uqac_project` avec `{"action": "write_dossier", "project": <dossier>, "short_title": <2 à 4 mots>,
   "dossier": {…}}` — les champs : `titre`, `code_projet`, `approuve_par`, `approuve_le`, `historique`, `contexte`,
   `donnees`, `criteres` ({loi, benefices, desuetude}), `criteres_note`, `problematique`, `besoins`, `clientele`,
   `approche`, `situation_souhaitee`, `contexte_technologique`, `portee_inclus`, `portee_exclus`, `dependances`,
   `initiatives`, `scenarios`, `scenarios_note`, `duree_planification_mois`, `duree_execution_mois`,
   `budget_execution_k`, `benefices`, `debut_planification`, `jalons`, `efforts`, `budget`,
   `reserves_justification`, `repartition`, `capitalisation`.
3. **historique** : ta ligne `{"version": "", "description": "Rédaction de la version V<n> par l'agent uqac",
   "date": <JJ/MM/AAAA>, "contributeur": "agent uqac"}` à la suite des lignes existantes ; l'outil la numérote.
4. L'outil enregistre `2-dossier-opportunite/DO_<AAAAMMJJ>_<Titre-court>_V<n>.docx` (jamais d'écrasement) et
   répond « ⚠ À revoir selon le guide du SCT » quand quelque chose ne suit pas le guide (aucun critère
   d'autorisation, pas de statu quo, nombre de jalons, répartition qui ne balance pas) : corrige et réécris,
   ou, si l'information manque, dis-le à l'usager.
5. Texte : en français, phrases courtes ; uniquement ce que l'usager a dit ou ce qu'une source dit. La
   situation souhaitée ne nomme pas de solution. Ce qui reste inconnu : « À préciser ».
6. Montre un résumé section par section (une ligne chacune, avec les totaux calculés) et le lien du fichier Word.

## 6. Faire relire et approuver (carte `approbation`)

Comme pour la fiche d'initiative (étape 5 du skill `fiche-initiative`), avec `read_dossier` au lieu de
`read_fiche` :

- Avant le formulaire : le lien du `.docx`, le dossier `2-dossier-opportunite`, et comment commenter dans Word.
- `clarify` : « Approuvez-vous le dossier d'opportunité V<n> (DO_<…>_V<n>.docx) ? », choix exactement
  [« Approuver », « Modifier selon mes commentaires dans Word », « Rejeter », « Ouvrir le dossier dans Word »].
- **Ouvrir le dossier dans Word** : `open_file` avec le chemin du `.docx`, le même guide des commentaires Word,
  puis la même question.
- **Modifier** : `read_dossier`, valide chaque commentaire non résolu (clarté, cohérence, exactitude, place dans
  le gabarit, effet sur le dossier), tableau des verdicts, décisions de l'usager pour les douteux, puis
  `write_dossier` (V<n+1>) avec la ligne « Révision V<n+1> selon les commentaires de <auteur(s)> ».
- Enregistre la question, la décision et chaque commentaire dans `<AAAAMMJJ>_DO_Questions-Reponses_7-Approbation.md`.
- **Approuver** : le dossier est prêt à être présenté pour autorisation de la phase de planification (c'est
  l'usager qui le dépose). Termine la carte d'approbation, puis `start_phase` avec `"phase": 3` (dossier
  d'affaires). Termine par un formulaire `clarify` : « Suite du projet » [« Lancer le dossier d'affaires »,
  « Pas maintenant »] ; « Je peux aussi : » (`multi_select`) [« Enregistrer la décision dans Memory Wiki »,
  « Ajouter les documents de la phase aux sources SourceBook du projet »].
- **Rejeter** : le projet est en pause ; propose d'enregistrer la décision et sa raison dans Memory Wiki.

## Pause et reprise

`save_state` après l'analyse, après chaque ronde, après `write_dossier` et après une relecture lue. À la reprise,
la carte courante dit l'étape ; les fichiers de `2-dossier-opportunite/userreference/` disent où elle en était.

## Pièges

1. **Inventer** un montant, une durée, un nom, une date ou une initiative comparable : « À préciser », ou
   « [non vérifié] » pour une initiative sans source.
2. **Choisir la solution** : le dossier d'opportunité retient des scénarios à analyser ; le choix vient au
   dossier d'affaires.
3. **Calculer soi-même** les totaux : donne les parts, l'outil calcule.
4. **Redemander** ce que la fiche d'initiative ou ses questions et réponses établissent déjà.
5. **Oublier le statu quo** ou les scénarios écartés et leur raison.
6. **Écraser** une version ou écrire le dossier en Markdown : chaque rédaction est un nouveau `.docx` par
   `write_dossier`.

## Vérification

- [ ] La phase 1 a été relue en entier (fiche, revue, questions et réponses) avant la première question
- [ ] Chaque nouveau document de la phase 2 est revu, et l'analyse est écrite avec ses sources
- [ ] Au moins un critère d'autorisation est « Oui » et justifié
- [ ] Les scénarios comprennent le statu quo et les options écartées avec leur raison
- [ ] Chaque montant et chaque durée vient de l'usager ou d'une source, sinon « À préciser »
- [ ] Le dossier est un `.docx` écrit par `write_dossier`, sans « ⚠ À revoir » laissé sans explication
- [ ] Chaque question et sa réponse sont dans le fichier de son thème, dans `2-dossier-opportunite/userreference/`
- [ ] Chaque étape finie a sa carte terminée, dans l'ordre
- [ ] L'usager a reçu le lien du fichier Word avant la question d'approbation, et sa décision est connue
