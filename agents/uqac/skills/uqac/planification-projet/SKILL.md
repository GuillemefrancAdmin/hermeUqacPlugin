---
name: planification-projet
description: "Mener la planification d'un projet UQAC (phase 4 du processus LGGRI) à partir du dossier d'affaires approuvé : charte de projet et plans de gestion, analyse détaillée et architecture, backlog initial, en documents Word, avec des rondes grill-me et l'accord de l'usager pour démarrer l'exécution."
version: 0.1.0
author: "GuillemefrancAdmin"
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [uqac, lggri, planification, charte, backlog, gestion-de-projet]
    related_skills: [dossier-affaires, realisation-projet, grill-me]
---

# Planification d'un projet UQAC (phase 4)

Prépare l'exécution : les règles du projet (charte), ce que la solution doit faire et comment (analyse et architecture),
puis le travail découpé en tâches (backlog). La phase finit par l'accord de l'usager pour démarrer.

## Quand l'utiliser

- Le dossier d'affaires vient d'être approuvé et l'usager a choisi « Passer à la planification ».
- `/uqac resume` sur un projet dont la « Phase courante » est « 4 · Planification ».

## Le tableau kanban de la phase

| Ordre | Clé | Étape | Terminée quand |
|---|---|---|---|
| 1 | `charte` | 1. Charte et plans de gestion | La charte est enregistrée en Word. |
| 2 | `valider-charte` | 2. Valider la charte | L'usager a choisi « Approuver ». |
| 3 | `architecture` | 3. Analyse et architecture | Le document est enregistré en Word. |
| 4 | `valider-architecture` | 4. Valider l'architecture | L'usager a choisi « Approuver ». |
| 5 | `backlog` | 5. Backlog initial | Le backlog est enregistré en Word. |
| 6 | `approbation` | 6. Accord pour démarrer | L'usager a choisi « Approuver ». |

Les cartes 1, 3 et 5 se terminent par le passage d'étape (`step_summary`, la question, `card_done`). Les cartes 2, 4 et 6
sont des étapes d'approbation : `card_done` avec `gate` = la décision, `summary` et `audio`, sans autre question.

Comment écrire et garder les documents Word : `references/documents-word.md`. Lis-le avant le premier.

## 1. Charte et plans de gestion (carte `charte`)

1. Relis en entier le dossier d'affaires approuvé (`read_affaires`) : portée, jalons, parties prenantes, gouvernance,
   risques, efforts, coûts. C'est la source de la charte ; ne redemande rien de ce qu'il établit.
2. Nouveaux documents, un seul `clarify` : [« Parcourir… (un fichier) », « Parcourir… (un dossier) », « Taper le chemin »,
   « Aucun nouveau document »]. Exemples : soumission, projet de contrat, gabarit de charte, règles d'approvisionnement.
3. Rondes `grill-me`, seulement sur ce que la charte ajoute :
   - ronde 1 : seuils d'autorité de la personne chargée de projet (coût, délai, portée), suivi d'équipe en plus du comité,
     critères d'acceptation avant la mise en service, signataire, classement des documents ;
   - ronde 2 : qui autorise l'usage des réserves (même seuil que celui de la ronde 1), transition et retour arrière, critère
     et date de clôture, responsables de l'exploitation.
4. Rédige la charte selon `references/charte-structure.md`, puis `save_document` (`charte`).
5. Fais la relecture indépendante (voir plus bas), corrige, puis passe à l'étape suivante.

## 2, 4 et 6. Faire valider (cartes `valider-charte`, `valider-architecture`, `approbation`)

Donne le lien du document (et celui de la copie de comparaison). **N'ouvre pas Word de toi-même.** Rappelle en deux lignes
ce qui reste ouvert, puis un seul `clarify` :

- « Approuver la <document> V<n> » (à la carte 6 : « Approuver la planification et démarrer l'exécution ») ;
- « Ouvrir dans Word pour relire » : `open_file`, `card_wait`, `save_state` avec `pause: true` et comme prochaine action
  « lire les commentaires (read_document), écrire la version suivante, demander l'approbation » ; au retour, `card_start` ;
- « Modifier : je décris les changements ici » : applique, enregistre la version suivante et repose la question. Ne termine
  pas la carte tant que l'usager n'a pas approuvé ;
- « Pause : on continue plus tard ».

## 3. Analyse et architecture (carte `architecture`)

Rondes ciblées sur ce que le DA et la charte laissent ouvert : exigences, intégrations, données et leur durée de vie,
accès, environnements, reprise des données. Document `architecture` : objet et sources ; exigences fonctionnelles et non
fonctionnelles (numérotées) ; vue d'ensemble, composants, parcours, données, sécurité ; environnements ; reprise des
données ; règles de configuration ; points à valider (quoi, qui, avant quand) ; traçabilité vers les jalons et les critères
d'acceptation ; approbation. Même relecture indépendante.

## 5. Backlog initial (carte `backlog`)

Découpe chaque jalon de la charte en tâches numérotées `T<jalon>.<n>`, et les travaux qui les traversent en `T0.<n>`. Pour
chacune : période, priorité, exigences couvertes, critère d'acceptation vérifiable, ressources (jours-personnes), source.
Les points à valider de l'architecture sont les premières tâches de leur jalon. Vérifie avec un outil que la somme des
efforts égale celle du DA, ou explique l'écart. Finis par les points ouverts. Même relecture indépendante.

## Relecture indépendante

Après chaque `save_document` d'un document à approuver : `independent_review` avec `document`, puis `delegate_task` avec le
texte rendu, mot pour mot. Vérifie chaque constat toi-même, enregistre-les (`findings`), corrige le certain dans une seule
nouvelle version, et dis à l'usager, dans la question d'approbation, ce qu'il lui reste à trancher.

## Fin de la phase

« Approuver » à la carte 6 : `card_done`, puis `phase_summary`, propose sa vidéo de présentation comme l'outil le demande (seulement les documents de cette phase ; l'usager approuve le scénario), puis `start_phase` avec `"phase": 5` et le skill
`realisation-projet`.

## Journal

`4-planification/userreference/<AAAAMMJJ>_PLAN_Questions-Reponses_<Thème>.md`, thèmes `1-Charte`, `2-Architecture`,
`3-Backlog`, `4-Approbation` (l'accord pour démarrer). La validation d'un document va dans son thème.

## Pièges

1. **Ajouter sans le dire** : ce que tu déduis et que le DA approuvé ne contient pas (un jalon, un rôle) se signale dans le
   résumé de l'étape et dans la question d'approbation.
2. **Deux seuils différents** pour la même autorité rendent la gouvernance contradictoire.
3. **Un critère invérifiable** (« fonctionne bien ») : dis comment on le vérifie.
4. **À la reprise**, un résumé d'étape déjà fait mais pas accepté : refais `step_summary` avec le même texte, puis pose la
   question rendue.
