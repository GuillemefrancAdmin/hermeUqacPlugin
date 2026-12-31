---
name: dossier-opportunite
description: "Rédiger le dossier d'opportunité d'un projet UQAC (phase 2 du processus LGGRI, gabarit « Dossier d'opportunité allégé » du Secrétariat du Conseil du trésor), en document Word : d'abord le notebook SourceBook du projet (documents du projet et recherche approfondie des meilleures solutions actuelles, la référence de tout le projet), puis la fiche d'initiative approuvée, une analyse de faisabilité et d'alignement, les options de solution et des rondes grill-me."
version: 0.3.3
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

`start_phase` (phase 2) a créé le tableau ; les cartes suivent les étapes de ce skill. 
Termine chaque carte selon « Passage d'une étape à la suivante » dans tes instructions : `step_summary` (le résumé écrit et le résumé audio de l'étape), la question à l'usager, puis `uqac_project` `{"action": "card_done", "project": <dossier>, "phase": 2, "card": <clé>, "summary": <une ligne>, "gate": <sa réponse>}`.

| Ordre | Clé | Étape | Terminée quand |
|---|---|---|---|
| 1 | `sourcebook` | 1. Constituer le SourceBook | Le notebook du projet existe, avec ses documents et une recherche approfondie par sujet lié à l'objectif du projet, et l'état de l'art est écrit. |
| 2 | `faisabilite` | 2. Analyser | L'analyse de faisabilité et d'alignement est écrite. |
| 3 | `valider-analyse` | 3. Valider l'analyse | Chaque point de l'analyse a une réponse de l'usager ou est « À préciser ». |
| 4 | `options` | 4. Proposer les options | Les initiatives comparables et les scénarios sont proposés, et chaque solution proposée (hors statu quo) a son notebook SourceBook avec sa recherche approfondie. |
| 5 | `evaluer-options` | 5. Évaluer les options et chiffrer | Scénarios retenus, échéancier, budget, jalons et efforts sont décidés. |
| 6 | `redaction` | 6. Rédiger | Le dossier est enregistré en Word (`write_dossier`). |
| 7 | `approbation` | 7. Faire relire et approuver | L'usager a choisi « Approuver » ou « Modifier ». |

Pendant une relecture dans Word : `card_wait`, puis `card_start` au retour. Une révision ajoute ses cartes comme
dans la fiche d'initiative (`revision-v<n+1>`, `approbation-v<n+1>`).

## 1. Constituer le SourceBook du projet (carte `sourcebook`)

Le notebook SourceBook du projet est **la référence de tout le projet** : ses documents et l'état de l'art des
solutions. Il se constitue au tout début de la phase 2, avant toute analyse et toute question.

0. **Les faits nécessaires, d'abord** (« Faits nécessaires à la phase » dans tes instructions) : relis la dernière fiche
   et les questions et réponses de la phase 1, puis `facts` (phase 2) ; l'usager peut chercher ce qui manque pendant
   que tu fais les recherches.
1. Appelle `uqac_project` avec `{"action": "create_sourcebook", "project": <dossier>}`. Il crée le notebook une
   seule fois (« UQAC · <projet> », son id dans l'`AGENTS.md` : « Notebook SourceBook : nb_… ») et y ajoute les
   documents du projet : la dernière fiche, les questions et réponses, les notes et les documents fournis de
   chaque phase. Rappelé plus tard, il garde le notebook et n'ajoute que ce qui est nouveau. Si SourceBook n'est
   pas chargé, l'outil le dit : transmets-le à l'usager (`/uqac init`) et continue à l'étape 2 sans notebook, en
   notant « SourceBook à constituer » dans la note de reprise.
2. Tire de la fiche l'**objectif du projet** : `create_sourcebook` le donne (titre, situation souhaitée,
   difficultés, bénéfices). Formule le **type de projet** en une phrase, sans nommer de solution (ex. « gestion
   des données et des rapports d'essais d'un laboratoire universitaire accrédité »).
3. **Recherche approfondie sur chaque sujet lié à l'objectif du projet.** Déduis de l'objectif de 4 à 8 sujets
   de recherche : un sujet par besoin, difficulté ou bénéfice important de la fiche, plus le type de projet
   lui-même. Exemples pour un laboratoire d'essais : les systèmes de gestion de laboratoire (LIMS) pour un
   laboratoire accrédité ; la saisie automatique des données des instruments (viscosimètres, balances,
   réfractomètres) ; l'intégrité des données et la traçabilité selon les normes du domaine ; la production
   automatisée des rapports ; ce qu'ont fait des laboratoires universitaires comparables. Pour **chaque** sujet,
   appelle `sourcebook_deep_research` avec `{"notebook": <nb_…>, "topic": <le sujet, précis>, "depth": "deep"}`,
   en anglais aussi quand la documentation du domaine est surtout en anglais (un appel de plus). Chaque sujet
   cherche : les meilleures solutions actuelles et leurs familles (marché, libre, infonuagique, sur mesure), ce
   qu'ont retenu des universités et des organismes publics (au Québec et ailleurs), les bonnes pratiques, les
   normes et les exigences (sécurité, Loi 25, accréditations), les coûts et les durées publiés. La recherche lit
   le web, ajoute les sources au notebook et en fait une synthèse citée. Enregistre aussitôt chaque page web
   qu'elle a lue avec `web_refs` (URL, titre, ce qu'elle apporte) : elle rejoint le notebook de la phase 2. Ne pose pas de question sur les sujets :
   montre la liste à l'usager et lance les recherches. Si une recherche ne rapporte rien d'utile, reformule le
   sujet et relance une fois.
4. Avec `sourcebook_search` sur le notebook (mode `hybrid`, puis `exhaustive` au besoin), rassemble ce qu'il
   faut pour l'état de l'art et écris `2-dossier-opportunite/userreference/<AAAAMMJJ>_DO_Etat-de-l-art.md` :

   ```markdown
   # État de l'art : <type de projet>

   Notebook SourceBook : <nb_…> (« UQAC · <projet> »)  ·  Recherche du <JJ/MM/AAAA>

   ## Objectif du projet et sujets de recherche
   | Sujet | Lien avec l'objectif | Sources ajoutées | Ce qui en ressort |

   ## Familles de solutions
   - <famille> : <ce que c'est, pour qui, forces, limites> (<source>)

   ## Solutions et produits les plus cités
   | Solution | Type | Utilisée par | Coût ou durée publiés | Source |

   ## Ce qu'ont fait des organismes comparables
   - <organisme> : <solution, résultat, durée, coût> (<source>)

   ## Bonnes pratiques, normes et exigences
   - <pratique ou exigence> (<source>)

   ## Ce que ça veut dire pour ce projet
   - <piste pour l'analyse, les initiatives comparables (2.1) et les scénarios (2.2)> (déduit)
   ```

   Chaque fait cite sa source du notebook ; rien sans source (une déduction est marquée « (déduit) »).
5. Enregistre ce résumé dans le notebook (`sourcebook_save_note`, titre « État de l'art — <JJ/MM/AAAA> ») pour
   qu'il serve aux phases suivantes.
6. Montre à l'usager en quelques lignes : le notebook (nom, nombre de sources), les sujets cherchés, les
   familles de solutions et les solutions les plus citées, et le chemin de l'état de l'art. Puis le passage à l'étape suivante (résumé écrit et audio,
   une question), `card_done` (`sourcebook`) une fois accepté, et passe à l'étape 2.

**Pour tout le reste du projet**, le notebook est la première référence : cherche-y (`sourcebook_search`) avant
d'affirmer un fait externe ; chaque nouveau document de l'usager y est ajouté en rappelant `create_sourcebook` ;
une nouvelle recherche (`sourcebook_deep_research`) s'y fait quand une question sort de ce qu'il contient.

Si le tableau de la phase a été créé avant cette étape, `resume` l'ajoute en tête : fais-la d'abord, même si
l'analyse est commencée.

## 2. Analyser la faisabilité et l'alignement (carte `faisabilite`)

**Aucune autre question avant que tout soit relu.**

1. Relis **toute** la phase 1 : la dernière fiche (`read_fiche`, phase 1), la revue des documents
   (`1-fiche-initiative/userreference/<AAAAMMJJ>_FI_Revue-documents.md`) et chaque fichier de questions et
   réponses de `1-fiche-initiative/userreference/`. Ce qui y est établi ne se redemande jamais.
2. Demande avec `clarify` s'il y a de **nouveaux documents** pour cette phase (soumissions, devis, inventaire,
   rapports, contrats, offres de fournisseurs, études) : choix exactement [« Parcourir… (un fichier) »,
   « Parcourir… (un dossier) », « Coller du texte », « Aucun document »] ; `pick_file` / `pick_folder` avec
   `"phase": 2` les copient dans `2-dossier-opportunite/userfileinput/`. Répète jusqu'à « C'est tout ».
   Lis chaque document en entier (`list_references`, phase 2) avant d'aller plus loin.
   Chaque nouveau document est ajouté au notebook du projet : rappelle `create_sourcebook`.
3. Lis l'état de l'art (`<AAAAMMJJ>_DO_Etat-de-l-art.md`) et cherche dans le notebook SourceBook du projet
   (`sourcebook_search`) ; lis aussi Memory Wiki (décisions passées, systèmes en place) et le guide LGGRI si
   l'usager l'a fourni.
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

## 3. Valider l'analyse (carte `valider-analyse`)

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

Déroulement qui marche :

1. **Avant la ronde 1, trouve toutes les analyses** : en plus de `<AAAAMMJJ>_DO_Analyse.md`, des analyses
   détaillées et une synthèse peuvent exister ailleurs dans le projet (par exemple un dossier `faisabilite/` à la
   racine, avec `synthese_faisabilite.md` et ses « Hypothèses ouvertes ») ; `resume` ne les liste pas. Cherche-les
   (`find <projet> -iname "*faisabilite*" -o -iname "*synthese*"`) et pars de leur liste d'hypothèses décisives
   autant que de « Ce qui manque ».
2. Numérote les questions **à la suite d'une ronde à l'autre** (Q1, Q2…), un thème après l'autre (1-Contexte,
   2-Besoins, 3-Portee). Cite dans la question l'identifiant de l'hypothèse (HF-A, HO2…) et l'enjeu chiffré
   (« la plus grande part des bénéfices », « le seuil de rentabilité ») : l'usager voit pourquoi la question compte.
3. **Après chaque formulaire, recalcule l'effet des réponses** sur les bénéfices, le seuil de rentabilité et
   l'échéancier (déduit, en une ligne), et dis-le avant la ronde suivante. Une réponse qui fait tomber la
   rentabilité ouvre aussitôt la question du critère de no-go (le promoteur accepte-t-il une justification
   surtout non financière ?).
4. **Une réponse qui contredit l'analyse** (ex. refus du découpage en lots, approvisionnement plus long) : ne
   l'accepte pas en silence ; la ronde suivante en montre les conséquences (calendrier déduit) et demande le plan
   en cas d'échec et la cible réaliste. Quand une réponse plus récente en rend d'autres caduques, écris-le sous la
   ronde (« Qx remplace Qy ») et pose une ronde courte pour accorder ce qui dépendait de l'ancienne réponse
   (date de go/no-go, découpage).
5. Fichiers : un fichier de thème qui existe déjà garde sa date et reçoit les rondes à la fin ; un thème nouveau
   prend la date du jour.
6. À la fin, ajoute à l'analyse une section « Validation de l'analyse (étape 3, <date>) » : ce qui est établi
   (avec les numéros de question), ce qui remplace les hypothèses de la synthèse, et ce qui reste « À préciser ».
   Le modèle financier ne se recalcule pas ici : note-le pour l'étape 5.

## 4. Proposer les options (carte `options`)

1. **Initiatives comparables (2.1)** : des projets semblables d'autres universités ou organismes publics
   québécois, avec le potentiel de mutualisation (un service commun, une solution partagée entre universités).
   Pars de l'état de l'art et du notebook SourceBook du projet (`sourcebook_search`) ; s'il en manque, lance une
   recherche ciblée (`sourcebook_deep_research` sur le même notebook). Cite la source. Sans source, marque
   « [non vérifié] » et ne donne ni coût ni durée.
2. **Scénarios (2.2)** : toutes les options envisageables, à partir des familles de solutions de l'état de l'art, y compris celles à écarter, avec une ligne de
   description et ta recommandation (retenu pour analyse ou non, et pourquoi). Toujours le **statu quo**,
   comme référence. Options du guide du SCT : modernisation de l'existant ; réutilisation d'une solution d'un
   autre organisme public ; service commun gouvernemental ; développement sur mesure ; acquisition d'une
   solution du marché ; logiciel libre ; solution infonuagique ; collaboration interorganisme ; hybride.
3. Écris-les dans `<AAAAMMJJ>_DO_Options.md` (même dossier).
4. **Un SourceBook par solution proposée.** Pour chaque scénario proposé, sauf le statu quo (le notebook du projet
   le documente déjà), retenu ou écarté :
   - `uqac_project` avec `{"action": "create_sourcebook", "project": <dossier>, "solution": <nom du scénario,
     tel qu'écrit dans les options>}` : il crée une seule fois le notebook « UQAC · <projet> · <solution> » (sa
     ligne dans l'`AGENTS.md` : « Notebook SourceBook solution « <solution> » : nb_… ») et y met l'état de l'art et
     les options comme contexte.
   - `sourcebook_deep_research` avec `{"notebook": <nb_… de la solution>, "topic": <la solution, appliquée à
     l'objectif du projet>, "depth": "deep"}`, en anglais aussi si la documentation est surtout en anglais.
     Ce qu'on cherche : ce qu'est la solution (produits ou approches précis, éditeurs), ses fonctions face aux
     besoins de la fiche, l'intégration avec l'existant, l'hébergement, la sécurité et les renseignements
     personnels (Loi 25), les licences et les coûts publiés, les durées de mise en œuvre, des organismes qui
     l'utilisent (universités, organismes publics), ses limites et ses risques.
   - Avec `sourcebook_search` sur ce notebook, ajoute à `<AAAAMMJJ>_DO_Options.md`, sous la solution : une fiche
     courte (fonctions clés, coûts et durées publiés, références, limites), chaque fait avec sa source, et
     l'id du notebook. Enregistre la même fiche dans le notebook de la solution (`sourcebook_save_note`, titre
     « Fiche de la solution — <JJ/MM/AAAA> »).
   - Une solution ajoutée plus tard (par l'usager, à l'étape 5) reçoit son notebook de la même façon. Rappeler
     l'action pour une solution qui en a déjà un garde le même notebook.
5. Montre les options dans un tableau : scénario, description, ta recommandation, notebook SourceBook (nombre de
   sources). Ces notebooks sont la référence et la documentation de chaque solution pour la suite : le
   dossier d'affaires et la planification compareront les solutions à partir d'eux.

À ce stade, **aucune solution n'est choisie** : on retient les scénarios qui seront analysés à la planification.

## 5. Évaluer les options et chiffrer (carte `evaluer-options`)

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

## 6. Rédiger (carte `redaction`)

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
   d'autorisation, pas de statu quo, nombre de jalons, répartition qui ne balance pas, chiffre manquant ou
   illisible, vérification impossible) : corrige et réécris,
   ou, si l'information manque, dis-le à l'usager.
5. Texte : en français, phrases courtes ; uniquement ce que l'usager a dit ou ce qu'une source dit. La
   situation souhaitée ne nomme pas de solution. Ce qui reste inconnu : « À préciser ».
6. Montre un résumé section par section (une ligne chacune, avec les totaux calculés) et le lien du fichier Word.

## 7. Faire relire et approuver (carte `approbation`)

Comme pour la fiche d'initiative (étape 5 du skill `fiche-initiative`), avec `read_dossier` au lieu de
`read_fiche` :

- Avant le formulaire : le lien du `.docx`, à partir de la V2 celui de la copie de comparaison (« Comparison link » :
  seulement ce qui a changé), le dossier `2-dossier-opportunite`, et comment commenter dans Word.
- `clarify` : « Approuvez-vous le dossier d'opportunité V<n> (DO_<…>_V<n>.docx) ? », choix exactement
  [« Approuver », « Modifier selon mes commentaires dans Word », « Rejeter », « Ouvrir le dossier dans Word »].
- **Ouvrir le dossier dans Word** : `open_file` avec le chemin du `.docx`, le même guide des commentaires Word,
  puis la même question.
- **Modifier** : `read_dossier`, valide chaque commentaire non résolu (clarté, cohérence, exactitude, place dans
  le gabarit, effet sur le dossier), tableau des verdicts, décisions de l'usager pour les douteux, puis
  `write_dossier` (V<n+1>) avec la ligne « Révision V<n+1> selon les commentaires de <auteur(s)> ».
- Enregistre la question, la décision et chaque commentaire dans `<AAAAMMJJ>_DO_Questions-Reponses_7-Approbation.md`.
- **Approuver** : le dossier est prêt à être présenté pour autorisation de la phase de planification (c'est
  l'usager qui le dépose). Termine la carte d'approbation, fais le résumé de la phase (`phase_summary`),
  propose sa vidéo de présentation comme l'outil le demande (seulement les documents de cette phase ; l'usager approuve le scénario), puis `start_phase` avec `"phase": 3` (dossier
  d'affaires). Termine par un formulaire `clarify` : « Suite du projet » [« Lancer le dossier d'affaires »,
  « Pas maintenant »] ; « Je peux aussi : » (`multi_select`) [« Enregistrer la décision dans Memory Wiki »].
  Avant ce formulaire, rappelle `create_sourcebook` : le dossier approuvé et les documents de la phase rejoignent
  le notebook du projet.
  Sur « Lancer le dossier d'affaires », charge le skill `dossier-affaires` et commence à son étape 1.
- **Rejeter** : le projet est en pause ; propose d'enregistrer la décision et sa raison dans Memory Wiki.

## Pause et reprise

`save_state` après l'état de l'art, après l'analyse, après chaque ronde, après `write_dossier` et après une relecture lue. À la reprise,
la carte courante dit l'étape ; les fichiers de `2-dossier-opportunite/userreference/` disent où elle en était.

## Pièges

1. **Sauter le SourceBook** : l'état de l'art vient avant l'analyse ; sans lui, les options et les initiatives
   comparables reposent sur ta mémoire.
2. **Inventer** un montant, une durée, un nom, une date ou une initiative comparable : « À préciser », ou
   « [non vérifié] » pour une initiative sans source.
3. **Choisir la solution** : le dossier d'opportunité retient des scénarios à analyser ; le choix vient au
   dossier d'affaires.
4. **Calculer soi-même** les totaux : donne les parts, l'outil calcule.
5. **Redemander** ce que la fiche d'initiative ou ses questions et réponses établissent déjà.
6. **Oublier le statu quo** ou les scénarios écartés et leur raison.
7. **Écraser** une version ou écrire le dossier en Markdown : chaque rédaction est un nouveau `.docx` par
   `write_dossier`.

## Vérification

- [ ] Le notebook SourceBook du projet existe (id dans l'`AGENTS.md`), avec les documents du projet et une
      recherche approfondie (`depth` « deep ») pour chaque sujet lié à l'objectif du projet, et l'état de l'art
      est écrit avec ses sources
- [ ] La phase 1 a été relue en entier (fiche, revue, questions et réponses) avant la première question
- [ ] Chaque nouveau document de la phase 2 est revu, et l'analyse est écrite avec ses sources
- [ ] Au moins un critère d'autorisation est « Oui » et justifié
- [ ] Les scénarios comprennent le statu quo et les options écartées avec leur raison
- [ ] Chaque solution proposée (hors statu quo) a son notebook SourceBook « UQAC · <projet> · <solution> », avec
      une recherche approfondie et sa fiche dans les options
- [ ] Chaque montant et chaque durée vient de l'usager ou d'une source, sinon « À préciser »
- [ ] Le dossier est un `.docx` écrit par `write_dossier`, sans « ⚠ À revoir » laissé sans explication
- [ ] Chaque question et sa réponse sont dans le fichier de son thème, dans `2-dossier-opportunite/userreference/`
- [ ] Chaque étape finie a sa carte terminée, dans l'ordre
- [ ] L'usager a reçu le lien du fichier Word avant la question d'approbation, et sa décision est connue
