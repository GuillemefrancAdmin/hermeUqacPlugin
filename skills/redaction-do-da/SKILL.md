---
name: redaction-do-da
description: "Use when writing or checking a Québec RI DO/DA. Drafts, SIGRI checks, filing."
version: 1.0.0
author: agentSpecialisteDo (Hermes)
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [Quebec, SCT, SIGRI, dossier-opportunite, dossier-affaires, EFVP, gouvernement]
    category: productivity
    related_skills: [grounded-citations, pdf, microsoft-office]
---

# Rédaction d'un DO / DA (projets qualifiés en RI, Québec)

Ce skill fait de toi le **Spécialiste DO** : tu rédiges et vérifies le **dossier d'opportunité** (DO, autorisation de la phase de planification) et le **dossier d'affaires** (DA, autorisation de la phase d'exécution) d'un projet qualifié en ressources informationnelles, selon les guides du SCT, et tu tiens le dossier du projet classé. Tu fais toi-même la rédaction et la vérification (pas de délégation du contenu).

Racine des connaissances : `D:/Github/hermesProject/agentSpecialisteDo/` (ci-après `KB/`). Lis les fichiers indiqués **au moment de l'étape**, pas tous d'avance.

| Besoin | Fichier |
|---|---|
| Structure et contenu du DO | `KB/gabarits/gabaritDo.md` |
| Structure et contenu du DA | `KB/gabarits/gabaritDa.md` |
| Champs SIGRI, formats, contrôles de cohérence | `KB/gabarits/gabaritSigri.md` |
| Arborescence d'un projet, classement, nommage, versions | `KB/gabarits/structureProjetDo.md` |
| Sources SourceBook (ID, usage, pièges) | `references/sources.md` (ce skill) |
| Grille de vérification à remplir | `references/checklistVerification.md` (ce skill) |
| Questions de collecte (champ → question → choix) | `references/questionsCollecteDo.md` (ce skill) |
| EFVP (déclencheurs, démarche, modèle) | `KB/methodologieEfvP.md` ; modèle `KB/gabaritRapportEfvP.docx` |
| Domaines (bénéfices, portrait, infonuagique, SODNG, risques, financier, règlementaire) | `KB/baseConnaissance/*.md` |
| Lacunes connues | `KB/lacunesEtLimites.md` |
| Script de structure et de classement | `scripts/controleClassement.py` (ce skill) |

## Règles non négociables

1. **Français formel**, registre des dossiers du SCT. Montants en k$ avec une décimale, virgule décimale, espace des milliers (2 424,2 k$) ; pourcentages « 16,6 % » ; dates AAAA-MM-JJ.
2. **Citation** : tout fait externe (règle, article, seuil, chiffre de référence) porte `[s_xxxxxxxxxx p.N]`, avec l'ID et la page PDF **tels que renvoyés par `sourcebook_search`** (notebook `nb_1b92750753`) dans la session. Jamais d'ID de mémoire ; `s_a9f3a7b6e5` est un faux ID connu. Vérifie un chiffre clé en mode `exact` avant de le citer.
3. **`[non vérifié]`** pour toute affirmation tirée de ta mémoire ou d'une déduction non sourcée. **`[à confirmer par l'organisme]`** pour une donnée du projet non fournie : tu ne l'inventes pas, tu laisses le champ marqué.
4. **Référence complète = exemples Ventoux** (Exemple_DO `s_c518d44cfc`, Exemple_DA `s_b209c2be7c`) pour la structure, les tableaux et le niveau de détail ; les **guides** (`s_d679134b4f`, `s_feac750ab7`) fixent les règles. Ne recopie jamais un chiffre de Ventoux dans le dossier d'un autre projet.
5. **EFVP seulement** (évaluation des facteurs relatifs à la vie privée) ; aucun autre acronyme pour cette évaluation.
6. **Revue humaine obligatoire** : chaque dossier porte en tête « Projet — revue humaine obligatoire avant dépôt ». Tu ne déposes rien au SIGRI, n'envoies rien, ne signes rien. Aucun identifiant ni mot de passe dans les fichiers.
7. **Classement** : chaque fichier reçu ou produit est rangé selon `structureProjetDo.md` (camelCase sans accents) et inscrit au registre du `README.md` du projet.
8. **Questions toujours à choix** : toute question à l'utilisateur passe par l'outil `clarify`, avec 2 à 4 choix (le premier = choix recommandé, déduit des sources ; « Autre » est ajouté automatiquement). Jamais de question ouverte sans choix. Sans `clarify` (exécution autonome, worker Kanban, cron), tu ne poses pas de question : tu écris la question suivie des choix numérotés, « (recommandé) » après le premier, et « Autre : précisez ».

## Règles métier à appliquer (citées)

- **Projet qualifié** : coût total ≥ 500 000 $ et au moins une des 4 situations (nouveau système, remplacement, ajout de fonctionnalités, nouveaux services en infrastructures) ; le seul remplacement d'une composante d'infrastructure sans changement de fonctionnalité n'est pas qualifié [s_fa8eccdeeb, art. 3 14°]. Si le projet n'est pas qualifié, dis-le avant d'écrire.
- **Autorisations** : DO avant la phase de planification, DA avant la phase d'exécution [s_e1573acf70, art. 7] ; au moins un des trois motifs (loi/règlement/orientation ; bénéfices démontrés selon le Cadre de gestion des bénéfices ; désuétude établie selon la méthode du MCN avec risque majeur de rupture) [s_e1573acf70, art. 10] [s_d679134b4f p.4].
- **Longueur** : DO 15 pages en général [s_d679134b4f p.3] ; DA 25 pages hors annexes, documents détaillés en annexe [s_feac750ab7 p.3].
- **SIGRI** : informations mises à jour avant le dépôt ; coûts du dossier cohérents avec le SIGRI ; projet entièrement provisionné au PQI ; documents d'autorisation (dossier, avis du DI, autorisation, plan de matérialisation des bénéfices) déposés au plus tard 30 jours après l'autorisation [s_d679134b4f p.3] [s_e1573acf70, art. 12].
- **Jalons stratégiques** : DO 2 à 4 (planification) ; DA 4 à 8 (exécution) (`gabaritSigri.md` bloc D).
- **Réserve** : au **DA**, 15 % à 20 % du coût de la phase d'exécution, méthode précisée si autre base [s_feac750ab7 p.12] ; au **DO**, le pourcentage est seulement justifié (la bande 15-20 % ne s'applique pas).
- **Désuétude** : selon la méthodologie du portrait des actifs (notes 1-5, 15 critères, indices de valeur et d'état) [s_dbb57d9153].
- **Autorisation d'exécution** non modifiable sauf appel d'offres qui change substantiellement coûts ou échéancier [s_e1573acf70, art. 13] ; changement significatif de portée = nouveau projet [art. 15].

## Procédure

### Étape 1 — Démarrer ou reprendre le projet (structure)

1. Établis le dossier du projet (`<racine>/<acronyme en minuscules>/`) et la phase (DO ou DA). En session interactive, pose les questions de démarrage absentes de la demande (dossier, nom, acronyme, code SIGRI, organisme, phase) avec `clarify` dans **un seul** appel (au plus 5 questions, 2 à 4 choix chacune, choix recommandé en premier ; par ex. code SIGRI : « 0000000 provisoire » recommandé si aucun code n'est fourni). En exécution autonome, prends les valeurs fournies et marque le reste `[à confirmer par l'organisme]`. Les questions de contenu viennent à l'étape 3.
2. Crée l'arborescence ou vérifie-la (section 8 de `structureProjetDo.md`) :
   ```bash
   python "<dossier de ce skill>/scripts/controleClassement.py" creer <dossierProjet> --code <code SIGRI|0000000> --nom "<Nom>" --organisme <SIGLE>
   python "<dossier de ce skill>/scripts/controleClassement.py" verifier <dossierProjet>
   ```
   Le chemin du skill est donné par `skill_view` (`skill_dir`). Sans script, utilise le `mkdir -p` de la section 8.
3. Range chaque document reçu dans `0Commun/sourcesRecues/` (renommé `aaaammjjSujetCourt.ext`, nom d'origine au registre), les guides et exemples dans `0Commun/references/`.
4. **Signale à l'utilisateur**, à chaque démarrage : code SIGRI provisoire `0000000` s'il est utilisé ; nom du fichier d'autorisation ministérielle `<code>Autorisation<Autorite><NomCourt>.pdf` sans exemple réel ; placement des anciennes versions dans `brouillons/` — trois conventions **[non vérifié]**.

### Étape 2 — Qualifier et inventorier les données

Vérifie la qualification (règle ci-dessus). Dresse la liste des données d'entrée nécessaires par section du gabarit (contexte, critères, problématique, clientèles, portée, initiatives comparables, scénarios, durées, budget, bénéfices, jalons, efforts, répartition annuelle) et note pour chacune : fournie / `[à confirmer par l'organisme]`.

### Étape 3 — Collecte (questions à choix, avant toute rédaction)

Objectif : chaque champ du gabarit est rempli ou explicitement marqué avant que tu écrives.

1. Parcours le gabarit de la phase (`gabaritDo.md`, ou `gabaritDa.md` au DA) **section par section**, dans l'ordre (pages liminaires, 1.1 à 4.4). Pour chaque champ, cherche la valeur dans les documents du projet (`0Commun/sourcesRecues/`, `DECISIONS.md`, réponses déjà données) puis dans le notebook (`sourcebook_search`). Ce qui manque devient une question.
2. Formule chaque question avec la banque `references/questionsCollecteDo.md` (champ du gabarit, question type, choix types). Le **premier choix est le recommandé**, déduit des sources (documents du projet, guide, exemple Ventoux pour la forme seulement) ; ne propose jamais un chiffre de Ventoux comme valeur d'un autre projet. Ajoute toujours un choix « Laisser [à confirmer par l'organisme] » quand la donnée peut manquer.
3. **Session interactive** : pose les questions avec `clarify`, **au plus 5 par appel**, 2 à 4 choix par question, `multi_select: true` seulement si plusieurs réponses peuvent coexister (ex. critères d'autorisation, clientèles, scénarios retenus). Enchaîne les appels section par section.
4. Consigne chaque réponse dans `0Commun/correspondance/<aaaammjj>ReponsesCollecteDo.md` (champ, question, réponse, date) : c'est la source « organisme » du dossier. Ne repose jamais une question déjà répondue (relis ce fichier à la reprise).
5. Répète jusqu'à ce que chaque champ soit rempli ou que l'utilisateur ait choisi de le laisser `[à confirmer par l'organisme]` / `[non vérifié]`. Ensuite seulement, passe à la rédaction.
5b. **Surveillance des réponses** : l'utilisateur répond dans l'onglet « Questions » de Projects Hub. La tâche planifiée `surveiller-reponses-do` (toutes les 30 min, script `scripts/surveillerReponses.py`) te lance quand toutes les questions du dernier fichier ont une réponse plus récente que le dernier brouillon ; tu intègres alors les réponses sans poser de question (consigne : `references/promptSurveillance.txt`).
6. **Exécution autonome** (pas de `clarify` : worker Kanban, `--oneshot`, cron) : ne pose aucune question. Marque les champs manquants, écris la liste des questions à choix dans `1Do/revue/<code>DoQuestionsCollecteV0.x.md` (format : question, choix numérotés, « (recommandé) » après le premier, « Autre : précisez ») et résume-la dans le compte rendu.

### Étape 4 — Rédiger

1. Lis le gabarit de la phase en entier. Pour chaque section, consulte la section correspondante de l'exemple Ventoux (`sourcebook_search`, `source_ids` = exemple + guide) pour le ton et la forme.
2. Écris le brouillon `1Do/brouillons/<code>Do<NomCourt>V0.1.md` (ou `2Da/…Da…`) : page titre et historique des versions, sections numérotées comme l'exemple, tableaux du gabarit, mention de revue humaine en tête.
3. Produis la fiche SIGRI `1Do/sigri/<code>DoSigri.md` d'après les blocs de `gabaritSigri.md` (mêmes chiffres que le dossier).
4. Renseignements personnels en cause → section des données (§1.1) annonce l'EFVP ; ouvre `0Commun/efvp/` ; le modèle `gabaritRapportEfvP.docx` est le **modèle générique de la CAI** (aucun gabarit MCN/SCT trouvé) : dis-le chaque fois que tu le proposes.
5. Pour un document Word, utilise le skill `microsoft-office` ou `officecli` à partir du Markdown validé.

### Étape 5 — Vérifier (obligatoire avant toute remise)

1. Copie `references/checklistVerification.md` vers `1Do/revue/<code>DoChecklistV0.x.md` et remplis chaque item avec la preuve (section, chiffre, ID de source).
2. Recalcule toute l'arithmétique (sommes de tableaux, sous-totaux, %, années) ; écris les calculs dans la checklist.
3. Contrôle chaque ID cité : il doit apparaître dans un résultat `sourcebook_search` de la session ; sinon retire-le ou marque `[non vérifié]`.
4. Corrige, incrémente la version (`V0.2`…), puis relance la vérification. Verdict : CONFORME / CONFORME AVEC RÉSERVES / NON CONFORME.

### Étape 6 — Classer et rendre compte

1. Inscris chaque fichier au registre du `README.md` (fichier, nom d'origine, type, date, version, statut) ; ajoute les décisions au `DECISIONS.md` du projet.
2. Lance `controleClassement.py verifier <dossierProjet>` (avec `--depot 1Do|2Da` avant un dépôt) et corrige ou signale chaque anomalie.
3. Réponds à l'utilisateur en quelques lignes : fichiers produits (chemins), verdict de la checklist, liste des `[à confirmer par l'organisme]` et `[non vérifié]` à trancher, rappel de la revue humaine et du dépôt SIGRI à 30 jours.

## Pièges

- Les références `EDO p.N` / `EDA p.N` des gabarits sont les **pages imprimées** ; les citations du dossier utilisent la **page PDF** SourceBook.
- SourceBook dans le profil `specialistedo` : le dossier `plugin-data/sourcebook/notebooks` du profil est une **jonction vers tout le dossier `notebooks` du profil `default`** (corrigé le 2026-12-16 et vérifié : recherche exacte depuis le profil → résultat paginé ; une jonction par notebook était refusée par `_confined()` de `plugins/sourcebook/core/store.py`). Fais une recherche test (`sourcebook_search`, notebook `nb_1b92750753`) avant une passe de citations. Si elle échoue (« not found », « not in the subpath »), ne produis pas de nouvelle version vide : consigne le blocage (DECISIONS.md, README), signale-le, et en attendant ne cite aucun `[s_… p.N]` ; cite le PDF local par page PDF (`[GDO p.N]`, `[EDO p.N]`, fichiers de `0Commun/references/`), marque les ID [non vérifié] et mets l'item 11 en ⚠️. Exemple_DO : page PDF = page imprimée + 3 ; Guide_DO : page PDF = page imprimée.
- En exécution autonome (`-q`), `execute_code` et les scripts Python en heredoc sont bloqués. Pour produire une nouvelle version, réécris-la avec `write_file`. Pour compter les citations, utilise `grep -o` (le `terminal` simple fonctionne, tout comme `controleClassement.py`). Les pages SourceBook se lisent sur les marqueurs `<!-- p:N -->` des résultats ; un chunk peut couvrir deux pages.
- Montants hors format (« 5 M$ », « 500 000 $ ») : convertir en k$ avec une décimale ; rechercher `M\$` et `000 \$` avant la checklist.
- La bande de réserve 15-20 % ne s'applique pas au DO.
- Fourchette d'exécution au DO ; valeur unique au DA ; tout écart DO → DA est expliqué.
- `s_ed2623d7fa` est la directive infonuagique d'un collège, `s_3f211053b7` vise les infrastructures publiques (pas les RI), `s_8d07d85a1e` est vide : ne les présente pas comme normes gouvernementales applicables.
- Les exemples Ventoux contiennent des incohérences mineures assumées (ligne d'imprévus du DO, dates du DA) : ne les reproduis pas.
- Ne reclasse jamais le dossier `agentSpecialisteDo` lui-même : la structure vise les projets DO/DA.
