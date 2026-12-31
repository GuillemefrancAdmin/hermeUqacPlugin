---
name: fiche-initiative
description: "Rédiger la nouvelle version de la fiche d'initiative d'un projet UQAC (formulaire FO-STI-001), en document Word, à partir des documents de référence de l'usager, d'une idée ou d'une fiche existante, après des rondes grill-me."
version: 0.9.4
author: "GuillemefrancAdmin"
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [uqac, lggri, fiche-initiative, gestion-de-projet, redaction]
    related_skills: [grill-me]
---

# Fiche d'initiative UQAC

Mène l'usager de son idée, ou d'une fiche déjà commencée, jusqu'à une nouvelle version complète de la
fiche d'initiative, selon le formulaire FO-STI-001 du Service des technologies de l'information.
C'est la première phase du processus LGGRI ; la suivante est le dossier d'opportunité.

## Quand l'utiliser

- L'usager tape `/uqac newProject` : le projet vient d'être créé (outil `uqac_project`), avec un dossier par phase.
- L'usager demande de rédiger, compléter ou mettre à jour une fiche d'initiative.

## 1. Recevoir l'entrée

### 1a. Documents de référence (toujours la première question)

Dès que le projet existe, avant toute autre question, demande avec `clarify` : « Avez-vous des documents de
référence pour cette fiche ou ce projet ? Par exemple une fiche d'initiative existante, des notes, des courriels,
une présentation, un rapport, une soumission ou un devis. », choix exactement
[« Parcourir… (un fichier) », « Parcourir… (un dossier) », « Coller du texte », « Aucun document »].

- **Parcourir… (un fichier)** : ouvre tout de suite la boîte de dialogue, outil `uqac_project` avec
  `{"action": "pick_file", "title": "Choisir un document de référence du projet", "project": <dossier du projet>, "phase": 1}`.
  L'outil copie le fichier dans `1-fiche-initiative/userfileinput/` du projet.
- **Parcourir… (un dossier)** : `{"action": "pick_folder", "title": "Choisir le dossier des documents de référence du
  projet", "project": <dossier du projet>, "phase": 1}`. L'outil copie le dossier avec tout son contenu dans
  `1-fiche-initiative/userfileinput/`.
- **Coller du texte** : demande-lui de coller le texte (une fiche, un courriel, des notes), puis enregistre-le tel quel
  dans `1-fiche-initiative/userfileinput/<AAAAMMJJ>_FI_Texte-colle-<n>.md`.
- Un chemin tapé dans la ligne libre : copie-le avec `{"action": "save_file", "project": …, "phase": 1, "path": <chemin>}`.
- Un fichier ou un dossier joint dans le clavardage (`[User attached file: …]`) : copie-le de la même façon.

Si l'outil répond par ✗, montre sa raison et repose la question à choix.

Après chaque document ajouté, repose la question : « Avez-vous un autre document de référence ? », choix exactement
[« Parcourir… (un fichier) », « Parcourir… (un dossier) », « Coller du texte », « C'est tout »], jusqu'à « C'est tout »
ou « Aucun document ». Ne les lis pas encore un à un : tu les liras tous à l'étape 1b.

Les documents sont toujours conservés dans le projet ; travaille toujours sur les copies de `userfileinput/`.
Enregistre chaque question, le choix de l'usager et le chemin de chaque copie dans le fichier du thème **1-Projet**
(voir « Journal des questions et réponses »), à la suite des questions de démarrage.

### 1b. Revoir tous les documents (avant toute question)

**Aucune question à l'usager** (ni l'étape 1c, ni l'étape 2) tant que chaque document reçu n'a pas été revu en
entier. Cette revue est ce qui te permet de poser des questions qui vont plus loin que les documents.

1. Liste les documents : `uqac_project` avec `{"action": "list_references", "project": <dossier du projet>, "phase": 1}`.
   L'outil rend chaque fichier de `1-fiche-initiative/userfileinput/`, sous-dossiers compris, numéroté.
2. Lis **chaque fichier de la liste, en entier**, avec `read_file` (Word, PDF, Excel, PowerPoint, texte, courriel).
   Un long document se lit par parties jusqu'à la fin : ne t'arrête pas à la première page. Une image : regarde-la
   si tu le peux. Un fichier marqué « not a document », ou illisible : note-le, sans l'inventer.
3. Écris la revue dans `1-fiche-initiative/userreference/<AAAAMMJJ>_FI_Revue-documents.md` :

   ```markdown
   # Fiche d'initiative : revue des documents de référence

   Projet : <nom du projet>
   Documents revus : <n> sur <n> (liste de list_references)

   ## 1. <chemin du fichier>
   - Type : <fiche d'initiative existante · courriel · notes · rapport · présentation · devis · autre>
   - Lu : en entier · partiellement (<pourquoi>) · illisible (<pourquoi>)
   - En bref : <deux ou trois phrases>
   - Faits pour la fiche : <champ du gabarit> : <fait> (un par ligne : personnes, situation actuelle, difficultés,
     situation souhaitée, bénéfices, parties prenantes, qualification, et les angles de découverte : déclencheur,
     ampleur, façon de faire actuelle, coûts, critères de réussite, dépendances, tentatives passées)

   ## Synthèse
   - Ce que les documents établissent : <champ ou angle> — <fait> (<document>)
   - Contradictions entre documents : <…> ou « aucune »
   - Ce qui manque ou reste vague : <champ ou angle> — <ce qui manque>
   - Pistes pour les questions : <ce qu'il faut creuser, et pourquoi>
   ```

   Chaque fait cite son document. N'écris que ce que disent les documents ; une déduction est marquée
   « (déduit) ». « Documents revus » doit égaler le nombre de la liste ; sinon, lis ceux qui manquent.
4. Dans ta réponse, montre en quelques lignes : chaque document et ce qu'il apporte (une ligne chacun), puis les
   contradictions et ce qui manque. Donne le chemin de la revue.

Les rondes de l'étape 2 partent de la synthèse de la revue : ce qui y est établi ne se redemande pas ; les
contradictions et ce qui manque sont les premières questions ; les pistes guident les questions de découverte.
Un document ajouté plus tard (dans une ronde, ou joint dans le clavardage) : copie-le, revois-le et ajoute sa
section et la mise à jour de la synthèse à la fin de la revue, avant la question suivante.

Sans aucun document, il n'y a pas de revue : passe à l'étape 1c.

### 1c. L'idée ou la fiche existante

- **Une fiche existante parmi les documents** (PDF, Word, Markdown ou texte collé) : reporte chaque champ dans le
  gabarit. Dresse la liste des champs vides, vagues ou contradictoires : ce sont les premières questions. Garde
  son numéro (FI-NNNNN) et son historique du flux. Un PDF exporté du système de la STI sort en désordre : voir
  `references/lecture-fiche-sti.md` pour le remettre en champs. Plusieurs fiches : demande avec `clarify` laquelle
  est la fiche de départ (un choix par fiche, au plus 4).
- **Une fiche déjà approuvée** (statut « Fiche approuvée ») : la toute première question, seule dans son
  formulaire, est l'objet de la nouvelle version, car elle décide du numéro : [« Une mise à jour de la fiche
  FI-NNNNN (même besoin, même numéro) », « Une nouvelle initiative qui fait suite à FI-NNNNN (numéro à
  attribuer) », « À préciser »]. Elle va dans le thème 1-Projet.
- **Pas de fiche, mais des documents qui décrivent le projet** : ne demande pas de décrire l'idée ; passe à
  l'étape 2, qui part de ce que disent les documents.
- **Aucun document, ou des documents qui ne disent pas ce qu'est le projet** : demande-lui de décrire son idée en
  texte libre, et garde ses mots. Tous les champs du gabarit restent à établir.

Enregistre ces questions et réponses dans le thème **1-Projet**.

### 1d. Les faits nécessaires

Avant la première ronde, et avant de terminer la carte `depart` : « Faits nécessaires à la phase » dans tes instructions
(`facts`, phase 1), en partant de ce que les documents et l'idée établissent déjà. Les rondes de l'étape 2 ne redemandent
pas ce que l'usager ne sait pas.

## 2. Comprendre le besoin (skill grill-me)

Charge le skill `grill-me` et suis-le pour choisir les questions : des rondes numérotées, en français, chaque
question avec ta réponse recommandée, dans l'ordre des dépendances. Pose autant de rondes qu'il le faut.

Pose chaque ronde avec des formulaires `clarify`, jamais en texte (voir « Poser les questions » dans tes
instructions) : un formulaire par thème, au plus 5 questions chacun, ta recommandation en premier choix.

Le but n'est pas de remplir le gabarit : c'est de **comprendre le projet** mieux que la fiche ne le dit.
Un champ rempli n'est pas un champ compris. Le texte d'une fiche existante est un point de départ :
creuse derrière chaque affirmation.

### Questions de découverte (le cœur de l'étape)

Avant chaque ronde, dresse pour toi la liste de ce que tu **ne sais pas encore** sur le projet, puis pose
des questions qui apportent un fait nouveau. Pour le thème 3-Besoin, établis au minimum :

| Angle | Ce qu'il faut apprendre |
|---|---|
| Déclencheur | Pourquoi maintenant ? Quel incident, échéance, fin de contrat, demande ou changement a lancé l'idée ? |
| Ampleur | Combien de personnes, de services, de dossiers, de transactions, de postes ou de serveurs sont touchés ? À quelle fréquence ? |
| Façon de faire actuelle | Comment le travail se fait aujourd'hui, étape par étape ; quels systèmes, fichiers ou outils ; quels contournements. |
| Coût du problème | Le temps perdu, les erreurs, les plaintes, les risques ou les coûts actuels ; un exemple concret récent. |
| Coût de ne rien faire | Ce qui arrive dans 1 à 2 ans si le projet n'a pas lieu. |
| Critères de réussite | Comment on saura que c'est réussi : un indicateur, une cible, une date. |
| Dépendances et contraintes | Autres projets, systèmes, fournisseurs, contrats, calendrier universitaire (sessions, fin d'année financière), budget pressenti. |
| Tentatives passées | Ce qui a déjà été essayé ou évalué, et pourquoi ça n'a pas suffi. |
| Personnes | Qui vit le problème au quotidien, qui décide, qui pourrait s'opposer. |

Règles des questions de découverte :
- **Jamais de question de confirmation.** Ne demande pas « Garder le texte de la fiche ? » ni « Le titre est-il
  bien X ? » pour une information que tu as déjà. Reprends-la telle quelle et dis-le avant la ronde.
  Une information déjà connue ne revient que si elle est vague, contradictoire ou incomplète, et la
  question porte alors sur ce qui manque (« La fiche dit "plusieurs services" : lesquels, et combien
  d'utilisateurs chacun ? »).
- Chaque question cite ce que tu sais déjà et demande le fait suivant : un chiffre, un exemple, un nom de
  système, une date, une conséquence.
- Tes choix proposés sont des hypothèses plausibles et précises tirées du contexte (par exemple des
  ordres de grandeur : « Moins de 50 », « 50 à 500 », « Plus de 500 »), pas « Oui / Non » sur ce que la fiche dit déjà.
- Une réponse de l'usager ouvre souvent une nouvelle question : suis le fil à la ronde suivante (pourquoi ?
  combien ? depuis quand ? et alors ?).
- Pose au moins deux rondes de découverte sur le thème 3-Besoin, même avec une fiche complète, sauf si l'usager
  dit « vas-y ».

### Champs du gabarit

Les réponses servent ensuite à remplir les champs du gabarit, regroupés par thème. Pose les questions d'une
ronde thème par thème, dans cet ordre :

| Thème | Champ | Ce qu'il faut établir |
|---|---|---|
| 2-Personnes | Personne promotrice | Le directeur ou la directrice du service qui porte l'initiative, son service et son courriel. |
| 2-Personnes | Personne mandataire | Qui mènera le travail, et son courriel. |
| 2-Personnes | Personne initiatrice | Qui a soumis l'idée, et son courriel (souvent l'usager). |
| 3-Besoin | Titre | Un titre court qui nomme le besoin, pas la solution. |
| 3-Besoin | Situation actuelle | Ce qui existe aujourd'hui et ce qui déclenche l'initiative. |
| 3-Besoin | Difficultés rencontrées | Les problèmes concrets, et les contraintes ou risques à considérer. |
| 3-Besoin | Situation souhaitée | Le résultat visé, sans imposer de solution. |
| 3-Besoin | Bénéfices | Les gains attendus ; mesurables quand c'est possible (coûts, temps, sécurité, conformité). |
| 3-Besoin | Parties prenantes | Les personnes, services ou groupes qui en bénéficient ou y participent, et **ce que chacun fait dans le projet** (décide, fournit les données, met à l'essai, utilise…). |
| 4-Qualification | Cartographie du processus | Existe-t-elle ? Oui ou Non. |
| 4-Qualification | Maintien d'un actif informationnel | Oui, Non ou Partiellement. |
| 4-Qualification | Obligation légale ou réglementaire | Oui ou Non ; si Oui, quelle loi ou quel règlement. |

Règles :
- Ne demande jamais ce que tu peux trouver : la revue des documents (`<AAAAMMJJ>_FI_Revue-documents.md`), les documents de référence (`userfileinput/`), la fiche fournie, le dossier du projet, le notebook SourceBook
  du projet, Memory Wiki.
- Ne devine jamais un nom, un courriel ou une date. Ce qui reste inconnu sera « À préciser ».
- « vas-y » : adopte toutes tes recommandations restantes comme réponses.
- Enchaîne les rondes sans demander à l'usager s'il en veut une autre : après chaque ronde, relis les réponses et
  pose la suivante sur ce qui reste flou, vague ou contradictoire.
- Arrête quand chaque champ a une réponse claire **et** que chaque angle de découverte ci-dessus a une réponse
  concrète (un fait, un chiffre ou un exemple), ou est assumé « À préciser » par l'usager ; passe alors
  directement à la rédaction (étape 3). Un champ rempli par la fiche existante ne suffit pas à arrêter.
- Un thème 2-Personnes ou 4-Qualification dont la fiche existante règle déjà tous les champs n'a pas de question
  (le thème 3-Besoin a toujours ses rondes de découverte) : ne crée pas son fichier
  de questions et réponses, marque quand même sa carte terminée (résumé : « repris de la fiche »), et dis-le
  dans la synthèse.

### Journal des questions et réponses (un fichier par thème)

Chaque question posée à l'usager est enregistrée, avec sa réponse, dans le fichier de son thème, dans
`1-fiche-initiative/userreference/` :

| Fichier | Questions |
|---|---|
| `<AAAAMMJJ>_FI_Questions-Reponses_1-Projet.md` | Nom du projet, dossier (enregistrés par l'outil `uqac_project`), documents de référence et chemin de leurs copies, idée ou fiche existante (étape 1) |
| `<AAAAMMJJ>_FI_Questions-Reponses_2-Personnes.md` | Personnes promotrice, mandataire et initiatrice |
| `<AAAAMMJJ>_FI_Questions-Reponses_3-Besoin.md` | Titre, situations actuelle et souhaitée, difficultés, bénéfices, parties prenantes |
| `<AAAAMMJJ>_FI_Questions-Reponses_4-Qualification.md` | Cartographie, actif informationnel, obligation légale |
| `<AAAAMMJJ>_FI_Questions-Reponses_5-Approbation.md` | La décision d'approbation (étape 5) et sa raison ; chaque commentaire Word de la relecture et ce qui a été changé |

- `<AAAAMMJJ>` est la date du fichier `_1-Projet.md` que l'outil `uqac_project` a créé : tous les
  fichiers du projet la gardent.
- Crée un fichier à sa première question ; ensuite, ajoute toujours à la fin, sans réécrire ce qui y est
  déjà. Enregistre chaque ronde tout de suite après les réponses de l'usager.
- Une question qui ne correspond à aucun thème va dans le thème le plus proche ; ne la perds jamais.

Chaque fichier a cette forme :

```markdown
# Fiche d'initiative : questions et réponses — <thème>

Projet : <nom du projet>

## Ronde 1 (JJ/MM/AAAA)

### Q1 — <la question, telle que posée>
- Champ : <le champ du gabarit visé>
- Recommandation : <ta réponse recommandée>
- Réponse : <la réponse de l'usager, dans ses mots>
```

- Le numéro de ronde et de question est celui de grill-me : une ronde peut toucher plusieurs thèmes ;
  chaque fichier en garde les questions de son thème.
- Une question sans réponse garde « Réponse : À préciser ».
- Après « vas-y », chaque recommandation adoptée a « Réponse : recommandation adoptée (vas-y) ».
- Une relecture « Modifier » (étape 5) s'ajoute aux mêmes fichiers, comme ronde suivante.
- Si `uqac_project` (`create`) a refusé un premier nom ou dossier (dossier déjà existant), le fichier
  `_1-Projet.md` ne contient que la tentative réussie : ajoute une note avec la tentative refusée, sa raison
  et la question reposée.
- Pour ajouter à la fin d'un fichier, utilise `execute_code` avec `open(chemin, "a", encoding="utf-8")` :
  un vrai ajout ne risque pas de réécrire le fichier, et évite de faire correspondre des lignes contenant
  des chemins Windows (barres obliques inverses) comme le demande `patch`.

Quand chaque champ est clair ou « À préciser », rédige sans demander la permission. Commence ta réponse
par la synthèse de grill-me, en quelques lignes : chaque champ et sa réponse, puis ce qui reste « À préciser ».

### Pause et reprise

L'usager peut s'arrêter à tout moment et reprendre plus tard avec `/uqac resume` (voir « Pause et reprise » et
« Reprendre un projet » dans tes instructions). Dans cette phase, mets à jour la note de reprise (`save_state`) :
- après l'étape 1a (documents reçus) et après la revue (1b) ;
- après chaque ronde enregistrée (étape 2), avec les questions encore en attente ;
- après `write_fiche` (« Prochaine action : approbation de la fiche V<n> ») ;
- après une relecture lue (`read_fiche`) dont les questions ne sont pas encore répondues.

À la reprise dans cette phase, l'étape courante du tableau dit où reprendre (sa carte indique l'étape du skill), et
la note et les fichiers disent où en était cette étape : documents à revoir, questions en attente, rédaction, ou
approbation (redonne alors le lien de la fiche et le formulaire d'approbation).

### Tableau kanban de la phase : une carte par étape

`/uqac newProject` a créé le tableau kanban de la phase 1 (« Tableau kanban » dans l'`AGENTS.md`) : une carte par
étape de ce skill, dans l'ordre, liées entre elles ; la première, `initialisation` (le projet et ses documents de référence), est l'étape courante. Le tableau est la
référence de l'avancement (voir « Tableau kanban de chaque phase » dans tes instructions). À la fin de chaque étape,
suis « Passage d'une étape à la suivante » dans tes instructions : `step_summary` (le résumé écrit et le résumé audio
de l'étape, dans `1-fiche-initiative/audio/`), la question à l'usager, puis `uqac_project` avec
`{"action": "card_done", "project": <dossier du projet>, "phase": 1, "card": <clé>, "summary": <une ligne : ce qui a été fait>,
"gate": <sa réponse>}` ; l'étape suivante devient l'étape courante.

| Ordre | Clé | Étape du skill | Terminée quand |
|---|---|---|---|
| 1 | `initialisation` | `/uqac newProject`, puis 1a | Le projet est créé (nom, dossier) et l'usager a choisi « C'est tout » ou « Aucun document » ; les documents sont copiés. Le résumé audio raconte les deux : le projet créé et les documents reçus. |
| 2 | `revue` | 1b | Chaque document est revu en entier et la revue est écrite (sans document : « aucun document »). |
| 3 | `depart` | 1c, 1d | L'idée ou la fiche de départ est connue, et les faits nécessaires sont demandés. |
| 4 | `personnes` | 2 (thème 2-Personnes) | Les champs du thème ont une réponse ou sont assumés « À préciser ». |
| 5 | `besoin` | 2 (thème 3-Besoin) | Les champs du thème et les angles de découverte ont une réponse ou sont « À préciser ». |
| 6 | `qualification` | 2 (thème 4-Qualification) | Les champs du thème ont une réponse ou sont assumés « À préciser ». |
| 7 | `redaction` | 3–4 | La fiche V1 est enregistrée en Word (`write_fiche`). |
| 8 | `approbation` | 5 | L'usager a choisi « Approuver », ou « Modifier » (voir ci-dessous). |

- Les rondes de l'étape 2 touchent plusieurs thèmes : termine les cartes `personnes`, `besoin`, `qualification`
  dans cet ordre, chacune dès que son thème est réglé et que la précédente est terminée. Entre-temps, `card_note`
  sur l'étape courante dit où en est la ronde.
- Pendant que l'usager relit la fiche dans Word : `card_wait` sur la carte d'approbation courante (« Relecture de la
  fiche V<n> dans Word ») ; à son retour (« Modifier selon mes commentaires dans Word » ou « Approuver »),
  `card_start` puis la suite.
- **Modifier** (une révision) : ajoute d'abord deux étapes, `card_add` `{"card": "revision-v<n+1>", "title":
  "Révision V<n+1> selon les commentaires"}` puis `{"card": "approbation-v<n+1>", "title": "Relecture et approbation
  de la fiche V<n+1>"}` ; puis termine la carte d'approbation courante (« Modifier — relecture de V<n> »). La révision
  devient l'étape courante ; termine-la quand V<n+1> est enregistrée.
- **Approuver** : termine la carte d'approbation courante (« Approuvée — V<n> »), fais le résumé de la phase (`phase_summary`),
  propose sa vidéo de présentation comme l'outil le demande (seulement les documents de cette phase ; l'usager approuve le scénario), puis `start_phase` (étape 5).
- Un thème « repris de la fiche » (sans question) : termine quand même sa carte, résumé « repris de la fiche ».

## 3. Rédiger la nouvelle version

La fiche est un document **Microsoft Word** (`.docx`), produit à partir du gabarit Word de l'UQAC
(`templates/fiche-initiative.docx`). Tu ne crées pas le fichier toi-même : tu donnes le contenu des champs à
l'outil `uqac_project`, qui remplit le gabarit.

1. Le gabarit `templates/fiche-initiative.md` décrit chaque champ et ses consignes (lignes « > Agent : ») :
   lis-le pour savoir quoi écrire. Dans le profil uqac, il est sous
   `plugins/uqac-project-management/agents/uqac/templates/` (copie aussi à `templates/` à la racine du profil).
2. En-tête :
   - **date** : la date du jour (JJ/MM/AAAA).
   - **numero** : celui de la fiche existante ; sinon « À attribuer » (le système de la STI l'attribue).
   - **statut** : « Brouillon ».
3. Texte : en français, phrases courtes, uniquement ce que l'usager a dit ou ce que tu as trouvé dans
   une source réelle. Un fait de ta mémoire est marqué [non vérifié]. Ce qui reste inconnu : « À préciser ».
   Un texte de plusieurs paragraphes : sépare-les par un saut de ligne. **benefices** et **parties_prenantes** sont
   des listes, un élément par bénéfice ou par partie prenante. Une partie prenante s'écrit
   « <personne, service ou groupe> — responsabilité : <ce qu'il fait dans le projet> », exactement ainsi : la page
   UQAC Projets en fait la liste « Personnes concernées ». Responsabilité inconnue : « — responsabilité : À préciser ».
4. **historique** : pour une fiche existante, garde ses lignes et ajoute la tienne à la fin ; pour une idée, une
   seule ligne : `{"version": "V<n>", "acteur": "agent uqac", "action": "Rédaction de la version V<n> par l'agent
   uqac", "date": <JJ/MM/AAAA>}`. Chaque ligne a sa colonne **version** : celle de la fiche produite par cette
   action. Une fiche reprise du système de la STI est la **V1** : ses lignes, sans version, deviennent « V1 » et ta
   première version est la **V2** (fichier `_V2.docx`). `write_fiche` numérote lui-même : il met la bonne version
   dans ta ligne (colonne et texte) et l'ajoute si elle manque ; annonce la version qu'il répond.
5. **obligation_legale** : « Non », ou « Oui — <loi ou règlement> ».

## 4. Enregistrer (document Word)

- Appelle `uqac_project` avec `{"action": "write_fiche", "project": <dossier du projet>, "short_title": <2 à 4 mots,
  par exemple « Evaluation VMware »>, "fiche": {"date": …, "numero": …, "titre": …, "statut": "Brouillon",
  "promotrice_nom": …, "promotrice_courriel": …, "promotrice_service": …, "mandataire_nom": …,
  "mandataire_courriel": …, "initiatrice_nom": …, "initiatrice_courriel": …, "situation_actuelle": …,
  "difficultes": …, "situation_souhaitee": …, "benefices": [ … ], "parties_prenantes": [ … ],
  "cartographie": …, "actif_informationnel": …, "obligation_legale": …, "historique": [ … ]}}`.
- L'outil enregistre `1-fiche-initiative/FI_<AAAAMMJJ>_<Titre-court>_V<n>.docx`, par exemple
  `FI_20261220_Evaluation-VMware_V1.docx`. Il choisit lui-même la version suivante et n'écrase jamais une
  version précédente. Si l'outil répond par ✗, corrige ce qu'il dit et rappelle-le.
- N'écris pas de fiche en Markdown : le livrable est le document Word.
- Dossier : celui du projet UQAC (le dossier dont l'`AGENTS.md` porte « Type : UQAC »).
  Après `/uqac newProject`, c'est le projet qui vient d'être créé. Sans projet, propose `/uqac newProject`.
- Les fichiers de questions et réponses, un par thème, sont à jour dans `1-fiche-initiative/userreference/` (voir l'étape 2).
- Montre la fiche complète dans la conversation (en texte, champ par champ) et donne le chemin du fichier Word.

## 5. Faire relire et approuver

L'usager relit la fiche dans Word et y ajoute ses **commentaires Word** (Révision › Nouveau commentaire) ; il
peut aussi corriger le texte directement. Tu lis ensuite ses commentaires pour rédiger la version suivante.

**Avant** de demander l'approbation, dis à l'usager où consulter la fiche et comment la commenter, dans ta
réponse, juste avant le formulaire :

> **Consulter la fiche :** [FI_<…>_V<n>.docx](<le lien « Link » rendu par `write_fiche`>)
> Dossier : `<chemin complet du dossier 1-fiche-initiative>`
> Ajoutez vos commentaires dans Word, enregistrez le document, puis choisissez « Modifier selon mes commentaires ».

À partir de la 2e version, l'outil fait aussi une **copie de comparaison** : ce qui a changé depuis la version
précédente, en suivi des modifications. Ajoute cette ligne avant « Dossier », avec le lien « Comparison link » :

> **Voir seulement ce qui a changé depuis la V<n-1> :** [FI_<…>_Comparaison-V<n-1>-V<n>.docx](<lien>)

La copie sert à relire : le document à approuver reste la version. L'usager peut commenter l'un ou l'autre ;
`read_fiche` lit les deux. Refuser un changement dans la copie ne change pas la fiche : `read_fiche` le signale, et tu
confirmes avec l'usager ce qu'il veut avant de l'appliquer. Pour comparer deux autres versions (« qu'est-ce qui a changé
depuis la V1 ? ») : action `compare_versions`, avec `"phase"` et `"versions": "1-3"`.

Puis demande avec `clarify` ; la question nomme le fichier (« Approuvez-vous la fiche d'initiative V<n>
(FI_<…>_V<n>.docx) ? »), choix exactement [« Approuver », « Modifier selon mes commentaires dans Word »,
« Rejeter », « Ouvrir la fiche dans Word »]. L'usager peut aussi taper ses changements dans la ligne libre.

- **Ouvrir la fiche dans Word** : appelle `uqac_project` avec `{"action": "open_file", "project": <dossier du
  projet>, "phase": 1, "path": <chemin complet du .docx>}`. Puis, dans ta réponse, affiche ce guide tel quel
  (remplace seulement `<fichier>`), avant le formulaire :

  > **La fiche est ouverte dans Word : <fichier>**
  >
  > **Comment me transmettre vos remarques : avec les commentaires de Word**
  > 1. Sélectionnez le texte à changer (un mot, une phrase ou un paragraphe).
  > 2. Onglet **Révision › Nouveau commentaire** (ou clic droit › **Nouveau commentaire**, ou **Ctrl+Alt+M**).
  > 3. Écrivez ce qu'il faut changer et pourquoi, par exemple : « Remplacer par Julie Tremblay » ou « Préciser :
  >    la hausse est de 300 % ».
  > 4. Un commentaire par remarque. Un fait nouveau (chiffre, nom, date) : écrivez-le dans le commentaire.
  > 5. Vous pouvez aussi corriger le texte directement : activez **Révision › Suivi des modifications** pour que
  >    je voie ce que vous avez changé.
  > 6. Un commentaire marqué **Résolu** est considéré comme réglé : je ne le traite pas.
  > 7. **Enregistrez** le document (Ctrl+S). Gardez son nom : je lis la version que j'ai rédigée.
  >
  > Quand c'est fait, choisissez **« Modifier selon mes commentaires dans Word »**. Je lirai chaque commentaire,
  > je l'appliquerai (ou je vous poserai une question s'il manque une information) et je rédigerai la version
  > suivante. Le document commenté est conservé tel quel.

  Puis repose la même question d'approbation (les mêmes quatre choix). Ce n'est pas une décision :
  enregistre-le, mais la décision reste à venir. Si l'outil répond par ✗, montre le chemin du fichier pour que
  l'usager l'ouvre lui-même, puis affiche le même guide.

Enregistre la question et la décision de l'usager dans le fichier du thème **5-Approbation**, puis :

- **Approuver** : la fiche est prête à être soumise dans le système de la STI (formulaire FO-STI-001) ;
  c'est l'usager qui la soumet. Termine la carte d'approbation courante (`approbation`, ou `approbation-v<n>`
  après une révision), puis appelle `uqac_project`
  avec `{"action": "start_phase", "project": <dossier du projet>, "phase": 2}` : il passe « Phase
  courante » à « 2 · Dossier d'opportunité » dans l'`AGENTS.md` et crée le tableau kanban de la phase 2.
  Termine par un formulaire `clarify`, jamais par une question écrite, avec deux questions :
  « Suite du projet » : [« Lancer le dossier d'opportunité », « Pas maintenant »] ; et « Je peux aussi : »
  (`multi_select`) : [« Enregistrer la décision dans Memory Wiki »]. Fais ce que l'usager a choisi. (Le notebook
  SourceBook du projet est créé à la première étape de la phase 2, avec les documents de la phase 1.)
- **Modifier selon mes commentaires dans Word** (ou des changements tapés dans la ligne libre) : voir
  « Réviser selon les commentaires » ci-dessous.
- **Rejeter** : le projet est en pause. Propose avec `clarify` d'enregistrer la décision et sa raison dans Memory Wiki.

### Réviser selon les commentaires

1. Lis la fiche relue : `uqac_project` avec `{"action": "read_fiche", "project": <dossier du projet>, "phase": 1}`
   (sans `path`, l'outil lit la version la plus récente). Il rend le texte actuel du document, chaque
   commentaire (auteur, endroit, texte visé, réponses, résolu ou non) et les modifications suivies.
   - ✗ « Word holds… » : demande à l'usager, avec `clarify`, d'enregistrer et de fermer le document
     ([« C'est fait », « Annuler »]), puis relis.
   - ⚠ « open in Word » : le rapport ne contient que ce qui est enregistré ; si l'usager vient de commenter,
     demande-lui avec `clarify` s'il a bien enregistré ([« C'est enregistré », « Je vais l'enregistrer »]).
   - Aucun commentaire, aucune modification suivie et rien de tapé : dis-le et demande ce qu'il faut changer
     avec `clarify` (une ronde grill-me).
2. **Le texte actuel du document est ta base**, pas ta mémoire : l'usager a pu corriger le texte directement.
   Garde ses corrections et les modifications suivies (ajouts gardés, suppressions retirées).
3. **Valide chaque commentaire non résolu avant de l'intégrer**, dans l'ordre du document, avec ses réponses (un
   commentaire résolu est déjà réglé ; une modification suivie se valide de la même façon). Pour chacun, vérifie :
   - **Clarté** : on comprend ce qu'il faut changer, et où (l'« Endroit » et le « Texte visé » le disent).
   - **Cohérence** : il ne contredit pas une réponse déjà donnée (fichiers de questions et réponses), la revue des
     documents, un autre commentaire ou un autre champ de la fiche. Signale la contradiction précise.
   - **Exactitude** : un fait nouveau (chiffre, nom, courriel, date, loi) est plausible et a une source (l'usager,
     un document) ; sinon il est marqué à confirmer, jamais inventé.
   - **Place dans le formulaire** : il va dans le bon champ ; il ne fait pas nommer une solution dans la
     « Situation souhaitée » ; il ne change pas le statut au-delà de « Brouillon » ; il ne sort pas de ce
     qu'est une fiche d'initiative (un détail de solution, de budget ou de planification relève des phases suivantes).
   - **Effet sur la fiche** : il améliore la fiche (plus précis, plus juste, plus complet) et n'enlève pas
     d'information utile sans raison.

   Classe chaque commentaire :

   | Verdict | Quand | Ce que tu fais |
   |---|---|---|
   | **Intégrer** | Clair, cohérent, exact, à sa place. | L'appliquer tel quel, sans demander. |
   | **Intégrer avec ajustement** | Juste sur le fond, mais mal placé, trop long, ou il nomme une solution. | Proposer ta formulation ou le bon champ. |
   | **À clarifier** | Flou, ou il demande un fait que tu n'as pas. | Poser la question. |
   | **Ne pas intégrer** | Il contredit une réponse ou un document, il est faux, ou il sort de la fiche. | Proposer de ne pas l'intégrer, avec la raison. |

4. Montre ta validation dans ta réponse, avant tout formulaire : un tableau, une ligne par commentaire
   (n°, endroit, commentaire résumé, verdict, raison en une phrase).
5. Pour **chaque commentaire qui n'est pas « Intégrer »**, demande la décision de l'usager avec `clarify`
   (au plus 5 par formulaire, comme une ronde grill-me) : la question cite le commentaire, ce qui pose
   problème et ta proposition ; choix [« <ta proposition> » (recommandée), « Intégrer tel que demandé »,
   « Ne pas intégrer », « À préciser »] ; pour « À clarifier », ta question avec tes réponses plausibles. Les
   commentaires « Intégrer » ne font pas l'objet d'une question. « vas-y » : adopte toutes tes propositions.
6. Enregistre chaque commentaire dans le fichier du thème **5-Approbation**, comme une question : « Commentaire
   <id> (<auteur>) sur <endroit> : <texte> », puis « Validation : <verdict> — <raison> », et en réponse la
   décision (ta proposition, l'usager, ou « intégré tel quel ») et ce qui a changé dans la fiche.
7. Rédige la version suivante avec `write_fiche` : tous les champs, révisés selon les décisions ; un
   commentaire « Ne pas intégrer » ne change rien ; « À préciser » laisse ou met « À préciser ». Le texte des
   commentaires n'est pas recopié dans la fiche. Ajoute à **historique** la ligne « Révision V<n+1> selon les
   commentaires de <auteur(s)> », avec la version « V<n+1> » et la date du jour. La version commentée reste telle quelle : c'est la trace
   de la relecture.
8. Dans ta réponse, résume en quelques lignes : chaque commentaire, la décision et ce qui a changé. Puis redemande
   l'approbation de la nouvelle version (étape 5 : le lien, le dossier, puis le formulaire).

## Pièges

1. **Inventer** un nom, un courriel, une date ou un chiffre. Écris « À préciser » et pose la question.
2. **Imposer une solution** dans la situation souhaitée : elle décrit le résultat, pas le moyen.
3. **Redemander** ce que la fiche existante dit déjà, ou faire confirmer une information connue : chaque
   question doit apporter un fait nouveau.
   **S'arrêter à la surface** : remplir les champs sans savoir l'ampleur, le déclencheur, la façon de faire
   actuelle, le coût du problème et les critères de réussite.
4. **Écraser** une version : chaque rédaction est un nouveau fichier V<n>.
   **Écrire la fiche en Markdown** ou créer le `.docx` toi-même : utilise `write_fiche`.
   **Questionner avant d'avoir tout revu** : chaque document de `list_references` est lu en entier et a sa
   section dans la revue avant la première question.
   **Intégrer un commentaire sans le valider** : chaque commentaire est vérifié (clarté, cohérence, exactitude,
   place dans le formulaire) ; un commentaire douteux se décide avec l'usager, jamais en silence.
   **Réviser de mémoire** : relis la fiche commentée avec `read_fiche` ; le texte du document et chaque
   commentaire non résolu font foi.
5. **Rédiger trop tôt** : pas de fiche tant qu'un champ reste flou sans être « À préciser ».
   **Demander s'il faut une autre ronde ou s'il faut rédiger** : enchaîne les rondes, puis rédige.
6. **Changer le statut** au-delà de « Brouillon » : l'approbation officielle se fait dans le système de la STI.

## Vérification

- [ ] Les documents de référence ont été demandés en premier, copiés dans `userfileinput/`
- [ ] Chaque document de `list_references` est revu en entier dans `<AAAAMMJJ>_FI_Revue-documents.md`, avant la première question
- [ ] Chaque champ du gabarit est rempli ou marqué « À préciser »
- [ ] Chaque angle de découverte (déclencheur, ampleur, façon de faire actuelle, coût du problème, coût de ne
      rien faire, critères de réussite, dépendances, tentatives passées, personnes) a un fait concret ou « À préciser »
- [ ] Aucune question n'a seulement fait confirmer une information déjà connue
- [ ] Aucun nom, courriel, date ou chiffre inventé
- [ ] La situation souhaitée ne nomme pas de solution
- [ ] La fiche est un document Word (`.docx`) écrit par `write_fiche` : une nouvelle version, au bon nom, dans le bon dossier
- [ ] Chaque étape finie a sa carte terminée, dans l'ordre, et le tableau montre l'étape courante (révisions comprises)
- [ ] Chaque question posée et sa réponse, du nom du projet jusqu'à la décision d'approbation, est dans le fichier de son thème, dans `1-fiche-initiative/userreference/`
- [ ] L'usager a reçu le lien et le chemin du fichier Word avant la question d'approbation
- [ ] Après « Modifier selon mes commentaires », chaque commentaire non résolu est validé (verdict et raison montrés), les douteux décidés par l'usager, et tout est enregistré dans 5-Approbation
- [ ] La note de reprise (`save_state`) est à jour après chaque ronde et chaque version
- [ ] La fiche a été montrée à l'usager et sa décision (Approuver, Modifier, Rejeter) est connue
