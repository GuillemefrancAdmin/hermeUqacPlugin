---
name: dossier-affaires
description: "Rédiger le dossier d'affaires d'un projet UQAC (phase 3 du processus LGGRI, gabarit « Dossier d'affaires allégé » du Secrétariat du Conseil du trésor), en document Word : à partir du dossier d'opportunité approuvé et des notebooks SourceBook du projet et de ses solutions, comparer les solutions, faire choisir la solution recommandée, puis établir bénéfices, gouvernance, risques, efforts et informations financières avec des rondes grill-me."
version: 0.1.3
author: "GuillemefrancAdmin"
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [uqac, lggri, dossier-affaires, gestion-de-projet, redaction, sct]
    related_skills: [dossier-opportunite, fiche-initiative, grill-me]
---

# Dossier d'affaires UQAC

Mène l'usager du dossier d'opportunité approuvé jusqu'au dossier d'affaires : le document qui permet de décider
d'**autoriser la phase d'exécution** du projet. Il suit le gabarit « Dossier d'affaires allégé » du Secrétariat du
Conseil du trésor (SCT), 25 pages au plus sans les annexes :

1. Description des besoins d'affaires (contexte, critères, problématique, besoins, portée et exclusions,
   échéancier et jalons, parties prenantes, gestion du changement) ;
2. Solutions analysées (solutions envisagées et leur comparaison, solution recommandée, résultats, bénéfices) ;
3. Gestion de projet et des risques (gouvernance, risques et mesures d'atténuation) ;
4. Efforts requis (jours-personnes, planification et exécution) ;
5. Informations financières (coût total par phase, répartition annuelle, incidence budgétaire, montage financier).

C'est la phase 3 ; la précédente est le dossier d'opportunité, la suivante la planification. Contrairement au
dossier d'opportunité, le dossier d'affaires **choisit la solution** et la chiffre de façon précise.

## Quand l'utiliser

- Le dossier d'opportunité vient d'être approuvé et l'usager a choisi « Lancer le dossier d'affaires ».
- `/uqac resume` sur un projet dont la « Phase courante » est « 3 · Dossier d'affaires ».
- L'usager demande de rédiger, compléter ou réviser le dossier d'affaires.

Si la phase 3 n'est pas commencée (pas de tableau kanban de la phase 3), le dossier d'opportunité doit d'abord
être approuvé : propose de terminer la phase 2.

## Le tableau kanban de la phase : une carte par étape

`start_phase` (phase 3) a créé le tableau. Termine chaque carte selon « Passage d'une étape à la suivante » dans tes instructions : `step_summary` (le résumé écrit et le résumé audio de l'étape), la question à l'usager, puis `uqac_project` `{"action": "card_done", "project": <dossier>, "phase": 3, "card": <clé>, "summary": <une ligne>, "gate": <sa réponse>}`.

| Ordre | Clé | Étape | Terminée quand |
|---|---|---|---|
| 1 | `relecture` | 1. Relire | Le DO approuvé, la phase 2, les notebooks et les nouveaux documents sont relus, et le point de départ est écrit. |
| 2 | `besoins-portee` | 2. Préciser | Besoins, portée et exclusions, échéancier et jalons, parties prenantes et gestion du changement sont établis. |
| 3 | `comparer` | 3. Comparer les solutions | Chaque solution analysée est décrite avec ses critères, avantages, inconvénients, coûts et durée, et la comparaison est écrite. |
| 4 | `choisir` | 4. Choisir | L'usager a choisi la solution recommandée. |
| 5 | `benefices-risques` | 5. Résultats, bénéfices, gouvernance, risques | Objectifs, bénéfices mesurables, plan de matérialisation, gouvernance et risques sont établis. |
| 6 | `efforts-couts` | 6. Chiffrer l'exécution | Efforts, coûts, réserves, répartition annuelle, incidence budgétaire et montage financier sont établis. |
| 7 | `redaction` | 7. Rédiger | Le dossier est enregistré en Word (`write_affaires`). |
| 8 | `approbation` | 8. Faire relire et approuver | L'usager a choisi « Approuver » ou « Modifier ». |

Pendant une relecture dans Word : `card_wait`, puis `card_start` au retour. Une révision ajoute ses cartes comme
dans la fiche d'initiative (`revision-v<n+1>`, `approbation-v<n+1>`).

## 1. Relire (carte `relecture`)

**Aucune question avant que tout soit relu.** Ce qui est établi ne se redemande jamais.

1. Relis le dernier dossier d'opportunité (`read_dossier`, sa version approuvée), et dans
   `2-dossier-opportunite/userreference/` : l'état de l'art, l'analyse, les options (avec la fiche de chaque
   solution) et chaque fichier de questions et réponses. Relis la fiche d'initiative au besoin (`read_fiche`).
2. Lis l'`AGENTS.md` : le notebook SourceBook du projet et un notebook par solution (« Notebook SourceBook
   solution « <solution> » : nb_… »). Ce sont tes références : cherche-y (`sourcebook_search`) avant d'affirmer
   un fait externe.
3. Demande avec `clarify` s'il y a de **nouveaux documents** pour cette phase : soumissions, résultats d'un avis
   d'intérêt ou d'un appel d'offres, estimations, EFVP, analyses de la planification, architecture, plans de
   gestion ; choix exactement [« Parcourir… (un fichier) », « Parcourir… (un dossier) », « Coller du texte »,
   « Aucun document »]. `pick_file` / `pick_folder` avec `"phase": 3` les copient dans
   `3-dossier-affaires/userfileinput/`. Répète jusqu'à « C'est tout ». Lis chaque document en entier
   (`list_references`, phase 3), puis rappelle `create_sourcebook` : ils rejoignent le notebook du projet.
4. Écris `3-dossier-affaires/userreference/<AAAAMMJJ>_DA_Point-de-depart.md` :

   ```markdown
   # Dossier d'affaires : point de départ

   Projet : <nom>  ·  Dossier d'opportunité approuvé : <DO_…_V<n>.docx>

   ## Repris du dossier d'opportunité
   - <section du DA> : <fait> (<source>)

   ## Scénarios retenus pour analyse
   | Scénario | Notebook SourceBook | Ce qu'on en sait | Ce qui manque pour le comparer |

   ## Ce qui manque pour le dossier d'affaires
   - <section> : <ce qui manque> → <la question à poser>
   ```

   Chaque fait cite sa source ; une déduction est marquée « (déduit) ».
5. Montre ce point de départ en quelques lignes et donne son chemin.
6. **Les faits nécessaires** (« Faits nécessaires à la phase » dans tes instructions) : `facts` (phase 3), en partant de
   ce que le point de départ établit déjà.

## 2. Préciser (carte `besoins-portee`)

Charge le skill `grill-me` et pose des rondes `clarify` (au plus 5 questions par formulaire, ta recommandation en
premier choix), en partant de « Ce qui manque ». Thèmes et fichiers (`3-dossier-affaires/userreference/`) :

| Thème | Fichier | Ce qu'il faut établir |
|---|---|---|
| 1-Besoins | `<AAAAMMJJ>_DA_Questions-Reponses_1-Besoins.md` | Ce qui a changé depuis le DO ; critères d'autorisation et leur démonstration ; besoins essentiels, importants, souhaitables (produit minimum viable) ; exigences de sécurité et de renseignements personnels ; comment les besoins ont été validés. |
| 2-Portee | `<AAAAMMJJ>_DA_Questions-Reponses_2-Portee.md` | Inclus ; exclusions et le projet qui les prend en charge ; pistes d'évolution ; durées de la planification (réelle) et de l'exécution ; début de l'exécution (mois, année) ; de 4 à 8 jalons stratégiques avec dates. |
| 3-Parties-prenantes | `<AAAAMMJJ>_DA_Questions-Reponses_3-Parties-prenantes.md` | Parties prenantes et leurs rôles (dont gouvernance, risques, bénéfices, sécurité) ; bénéficiaires chiffrés ; stratégie de gestion du changement (communication, formation, soutien). |

Mêmes règles que les phases précédentes : jamais de question de confirmation ; chaque question apporte un fait
(un chiffre, un nom, une date) ; « vas-y » adopte tes recommandations ; enchaîne les rondes sans demander s'il en
faut une autre. Enregistre chaque ronde tout de suite (« ## Ronde n (JJ/MM/AAAA) », « ### Qn — question »,
Section du DA, Recommandation, Réponse), en ajoutant à la fin du fichier avec `execute_code`
(`open(chemin, "a", encoding="utf-8")`). Mets à jour le point de départ et la note de reprise (`save_state`) après
chaque ronde.

## 3. Comparer les solutions (carte `comparer`)

1. Les solutions à comparer : le **statu quo** et chaque scénario retenu pour analyse au DO ; l'usager peut en
   ajouter une (elle reçoit son notebook : `create_sourcebook` avec « solution »).
2. Pour chaque solution, cherche dans son notebook (`sourcebook_search`). S'il manque ce qu'il faut pour la
   chiffrer ou la juger (coût d'exécution, coût récurrent, durée, part de ressources externes, hébergement et
   infonuagique, sécurité, services communs, retours d'organismes qui l'utilisent), lance une recherche ciblée
   (`sourcebook_deep_research` sur **ce** notebook, `depth` « deep ») ; enregistre chaque page web lue avec
   `web_refs` (elle rejoint le notebook de la phase 3). Les montants viennent d'abord des
   documents de l'usager (soumissions, estimations), puis des sources ; sinon « À préciser ».
3. Choisis des **critères de comparaison** et justifie-les : capacité de répondre aux besoins et à la portée,
   principes de l'architecture d'entreprise gouvernementale, orientations (infonuagique — décret 2026-02,
   sécurité de l'information — décret 1514-2021), sécurité et renseignements personnels, coûts, durée, risques,
   capacité de réalisation, ressources externes.
4. Repère les **services communs gouvernementaux** utilisables (authentification, données ouvertes…) et les
   sources officielles de données numériques (SODNG) en jeu.
5. Écris `3-dossier-affaires/userreference/<AAAAMMJJ>_DA_Comparaison.md` :

   ```markdown
   # Dossier d'affaires : comparaison des solutions

   ## Critères et pourquoi
   ## Solutions
   | Solution | Adéquation aux besoins | Coût exécution (k$) | Récurrence/an (k$) | Durée (mois) | Externes (%) | Hébergement | Avantages | Inconvénients | Sources |
   ## Sécurité et renseignements personnels
   ## Services communs et SODNG
   ## Recommandation (déduit)
   ```

   Chaque fait cite sa source (notebook, document) ; une déduction est marquée « (déduit) ».
6. Montre le tableau et ta recommandation, avec ses raisons.

## 4. Choisir (carte `choisir`)

`clarify` : « Quelle solution recommandez-vous dans le dossier d'affaires ? », une option par solution comparée
(ta recommandation en premier, marquée « (recommandée) »). Enregistre la question, la réponse et les raisons
dans `<AAAAMMJJ>_DA_Questions-Reponses_4-Solution.md`. La solution choisie sera implantée à l'exécution : son
notebook devient la référence technique du projet. Ajoute la décision à la comparaison.

## 5. Résultats, bénéfices, gouvernance et risques (carte `benefices-risques`)

| Thème | Fichier | Ce qu'il faut établir |
|---|---|---|
| 5-Resultats-Benefices | `…_DA_Questions-Reponses_5-Resultats-Benefices.md` | Objectifs d'affaires, résultats attendus et moyens retenus ; bénéfices mesurables (indicateur, valeur initiale, cible, échéance), amélioration des services ou financiers ; plan de matérialisation (bénéfices suivis, fréquence, méthode, responsable, jusqu'à 5 ans après la fin). |
| 6-Gouvernance-Risques | `…_DA_Questions-Reponses_6-Gouvernance-Risques.md` | Structure et instances de gouvernance, suivi et reddition de comptes, sécurité ; démarche de gestion des risques ; chaque risque avec probabilité et impact (1 à 4), mesures d'atténuation, niveau résiduel. |

Propose les risques à partir des notebooks, de la comparaison et des catégories du guide (légal, organisationnel,
ressources, budget, sécurité et renseignements personnels, technologie, acquisition) ; l'usager les juge. Pas de
risque « aucun fournisseur » si un avis d'intérêt a confirmé le marché.

## 6. Chiffrer l'exécution (carte `efforts-couts`)

Thème `7-Efforts-Couts` (`…_DA_Questions-Reponses_7-Efforts-Couts.md`) :

- Efforts en jours-personnes, internes et externes : la planification (efforts **réels**, par mise en œuvre,
  gestion de projet, gestion des risques) et l'exécution (les mêmes plus la gestion du changement), et le nombre
  de personnes de l'exécution.
- Coûts en k$ par catégorie (rémunération, ressources externes, impartition, acquisition/location) : la
  planification (montants réels) et l'exécution, avec les réserves pour aléas (risques connus) et imprévus
  (risques inconnus) ; le guide recommande 15 % à 20 % du coût d'exécution avant réserves. Les hypothèses et la
  méthode d'estimation.
- Répartition par année financière et par contributeur, investissements et dépenses ; ce qui est capitalisable.
  L'année financière de l'UQAC va du 1er mai au 30 avril (ex. « 2027-2028 » couvre mai 2027 à avril 2028).
- Incidence budgétaire après la mise en œuvre : amortissement (solution actuelle, nouvelle) et coûts
  d'exploitation et d'entretien (actuelle, nouvelle) par année ; les fonds pour l'exploitation.
- Montage financier : les sources de financement par année (fonds de l'UQAC, subventions, partenaires).

Les montants et les durées viennent de l'usager, des documents ou d'une source citée. Propose des ordres de
grandeur comme choix, jamais un chiffre présenté comme un fait. Donne seulement les parts : l'outil calcule les
totaux, les pourcentages et la gravité des risques, et vérifie que la répartition (5.2) et le montage (5.4)
égalent les coûts (5.1).

## 7. Rédiger (carte `redaction`)

1. Lis le gabarit `templates/dossier-affaires.md` (dans le profil uqac, sous
   `plugins/uqac-project-management/agents/uqac/templates/`) : il décrit chaque champ et ses consignes.
2. Appelle `uqac_project` avec `{"action": "write_affaires", "project": <dossier>, "short_title": <2 à 4 mots>,
   "affaires": {…}}` — les champs : `titre`, `code_projet`, `approuve_par`, `approuve_le`, `historique`,
   `acronymes`, `contexte`, `criteres`, `criteres_note`, `problematique`, `besoins`, `approche`, `portee_inclus`,
   `exclusions`, `evolutions`, `duree_planification_mois`, `duree_execution_mois`, `debut_execution`,
   `echeancier_facteurs`, `jalons`, `parties_prenantes`, `beneficiaires`, `gestion_changement`, `initiatives`,
   `solutions`, `solutions_note`, `solution_recommandee`, `services_communs`, `sodng`, `resultats`, `objectifs`,
   `benefices`, `materialisation`, `gouvernance`, `risques_demarche`, `risques`, `efforts`, `efforts_note`,
   `couts`, `couts_hypotheses`, `repartition`, `capitalisation`, `incidence`, `incidence_note`, `montage`,
   `montage_note`.
3. **historique** : ta ligne `{"version": "", "description": "Rédaction de la version V<n> par l'agent uqac",
   "date": <JJ/MM/AAAA>, "contributeur": "agent uqac"}` à la suite des lignes existantes ; l'outil la numérote.
4. L'outil enregistre `3-dossier-affaires/DA_<AAAAMMJJ>_<Titre-court>_V<n>.docx` (jamais d'écrasement) et répond
   « ⚠ À revoir selon le guide du SCT » quand quelque chose ne suit pas le guide (aucun critère, nombre de jalons,
   début d'exécution, statu quo, une seule solution recommandée, bénéfices, risques, réserves hors de 15 % à 20 %,
   répartition ou montage qui ne balancent pas, chiffre manquant ou illisible, vérification impossible) : corrige et réécris, ou, si l'information manque, dis-le à
   l'usager.
5. Texte : en français, phrases courtes ; uniquement ce que l'usager a dit ou ce qu'une source dit. Ce qui reste
   inconnu : « À préciser ».
6. Montre un résumé section par section (une ligne chacune, avec les totaux calculés) et le lien du fichier Word.

## 8. Faire relire et approuver (carte `approbation`)

Comme pour le dossier d'opportunité, avec `read_affaires` :

- Avant le formulaire : le lien du `.docx`, à partir de la V2 celui de la copie de comparaison (« Comparison link » :
  seulement ce qui a changé), le dossier `3-dossier-affaires`, et comment commenter dans Word.
- `clarify` : « Approuvez-vous le dossier d'affaires V<n> (DA_<…>_V<n>.docx) ? », choix exactement
  [« Approuver », « Modifier selon mes commentaires dans Word », « Rejeter », « Ouvrir le dossier dans Word »].
- **Ouvrir le dossier dans Word** : `open_file` avec le chemin du `.docx`, le même guide, puis la même question.
- **Modifier** : `read_affaires`, valide chaque commentaire non résolu (clarté, cohérence, exactitude, place dans
  le gabarit, effet sur les chiffres), tableau des verdicts, décisions de l'usager pour les douteux, puis
  `write_affaires` (V<n+1>) avec la ligne « Révision V<n+1> selon les commentaires de <auteur(s)> ».
- Enregistre la question, la décision et chaque commentaire dans `<AAAAMMJJ>_DA_Questions-Reponses_8-Approbation.md`.
- **Approuver** : le dossier est prêt à être présenté pour autoriser l'exécution (c'est l'usager qui le dépose,
  avec l'avis du dirigeant de l'information). Rappelle `create_sourcebook` (le dossier approuvé et les documents
  de la phase rejoignent le notebook), termine la carte d'approbation, fais le résumé de la phase (`phase_summary`),
  propose sa vidéo de présentation comme l'outil le demande (seulement les documents de cette phase ; l'usager approuve le scénario), puis `start_phase` avec `"phase": 4`
  (planification). Termine par un formulaire `clarify` : « Suite du projet » [« Passer à la planification »,
  « Pas maintenant »] ; « Je peux aussi : » (`multi_select`) [« Enregistrer la décision dans Memory Wiki »].
  À « Passer à la planification », suis le skill `planification-projet`.
- **Rejeter** : le projet est en pause ; propose d'enregistrer la décision et sa raison dans Memory Wiki.

## Pause et reprise

`save_state` après le point de départ, après chaque ronde, après la comparaison, après le choix, après
`write_affaires` et après une relecture lue. À la reprise, la carte courante dit l'étape ; les fichiers de
`3-dossier-affaires/userreference/` disent où elle en était.

## Pièges

1. **Redemander** ce que le dossier d'opportunité, la fiche ou leurs questions et réponses établissent déjà.
2. **Inventer** un montant, une durée, un nom, une date, un risque ou un bénéfice : « À préciser ».
3. **Choisir la solution à la place de l'usager** : tu recommandes, l'usager choisit (étape 4).
4. **Calculer soi-même** les totaux, les pourcentages ou la gravité : donne les parts, l'outil calcule.
5. **Oublier le statu quo** dans les solutions, ou marquer plus d'une solution « recommandée ».
6. **Ignorer les notebooks** des solutions : la comparaison et les coûts s'appuient sur eux et sur les documents.
7. **Écraser** une version ou écrire le dossier en Markdown : chaque rédaction est un nouveau `.docx` par
   `write_affaires`.

## Vérification

- [ ] Le DO approuvé, la phase 2 et les nouveaux documents ont été relus avant la première question, et le point
      de départ est écrit
- [ ] Chaque nouveau document est dans `3-dossier-affaires/userfileinput/` et dans le notebook du projet
- [ ] Les solutions comprennent le statu quo, chacune avec ses coûts, sa durée et ses sources (son notebook)
- [ ] L'usager a choisi la solution recommandée, et une seule est marquée « recommandée »
- [ ] De 4 à 8 jalons stratégiques datés, et le début de l'exécution
- [ ] Les bénéfices sont mesurables et ont un plan de matérialisation ; les risques ont leurs mesures
- [ ] Réserves de 15 % à 20 %, ou l'écart est justifié ; répartition et montage égalent les coûts
- [ ] Le dossier est un `.docx` écrit par `write_affaires`, sans « ⚠ À revoir » laissé sans explication
- [ ] Chaque question et sa réponse sont dans le fichier de son thème, dans `3-dossier-affaires/userreference/`
- [ ] Chaque étape finie a sa carte terminée, dans l'ordre
- [ ] L'usager a reçu le lien du fichier Word avant la question d'approbation, et sa décision est connue
