---
name: realisation-projet
description: "Mener la réalisation d'un projet UQAC (phase 5 du processus LGGRI), jalon par jalon : tableau des tâches tiré du backlog, rapport d'avancement en Word, décisions sur les enjeux, risques et demandes de changement, approbation des livrables de chaque jalon."
version: 0.1.0
author: "GuillemefrancAdmin"
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [uqac, lggri, realisation, execution, rapport-avancement, gestion-de-projet]
    related_skills: [planification-projet, cloture-projet, grill-me]
---

# Réalisation d'un projet UQAC (phase 5)

Suis l'exécution **jalon par jalon** : pour chacun, les mêmes cinq étapes. Tu organises, tu rends compte et tu fais
décider ; ce sont l'équipe et le fournisseur qui font les travaux.

## Quand l'utiliser

- La planification vient d'être approuvée et `start_phase` 5 est fait.
- `/uqac resume` sur un projet dont la « Phase courante » est « 5 · Réalisation ».

## Le tableau kanban de la phase

| Ordre | Clé | Étape | Terminée quand |
|---|---|---|---|
| 1 | `travaux` | 1. Guider les travaux | Les tâches du jalon sont au tableau et les points ouverts sont réglés. |
| 2 | `rapport` | 2. Rapport d'avancement | Le rapport est enregistré en Word. |
| 3 | `valider-rapport` | 3. Valider le rapport | L'usager a choisi « Approuver ». |
| 4 | `decisions` | 4. Décider | Chaque enjeu, risque élevé et demande de changement a sa décision au registre. |
| 5 | `approbation` | 5. Approuver le jalon | L'usager a approuvé les livrables du jalon. |

**Les étapes se répètent pour chaque jalon.** À la toute première étape, enregistre les jalons du backlog approuvé avec
`milestones` (sans la clôture, qui est la phase 6) ; l'outil refuse de terminer une étape sans eux. Quand un jalon est
approuvé, l'outil ajoute les étapes du suivant : `travaux-2`, `rapport-2`, `valider-rapport-2`, `decisions-2`,
`approbation-2`, et ainsi de suite. Prends la clé que donne le tableau. La phase, son résumé et la clôture viennent après le
dernier jalon. Si l'usager change les jalons à venir, rappelle `milestones` avec la nouvelle liste complète.

Comment écrire et garder les documents Word : `references/documents-word.md` du skill `planification-projet`.

## 1. Guider les travaux (`travaux`, `travaux-<n>`)

1. Au premier jalon : relis le backlog approuvé (`read_document`, `backlog`), enregistre les jalons (`milestones`), puis
   propose le tableau des tâches. Accepté : `task_board` avec toutes les tâches ({`id`, `title`, `milestone`, `body`}, 0 pour
   les travaux transversaux). L'outil crée le tableau `<projet>-5-taches`, chaque tâche après la précédente ; `after` nomme
   d'autres dépendances. Rappeler l'outil ne crée rien en double.
2. À chaque jalon : demande les nouveaux documents (contrat signé, avis, compte rendu du comité), puis une ronde `clarify`
   sur l'état réel des tâches et sur chaque point ouvert du jalon (effort non estimé, réserve, responsable).
3. Reporte les réponses dans les tâches (`task_board` : `done` et `result`, ou `note`).

Un tableau des tâches n'est pas le tableau des étapes de la phase : ne mets jamais l'un dans l'autre, et n'assigne pas ses
cartes à un agent (Hermes le lancerait).

## 2. Rapport d'avancement (`rapport`)

Compare la date du jour au début du jalon. Pas encore de travaux : un rapport serait vide ; propose
[« Pause : attendre les premiers travaux » (recommandé), « Produire un rapport de référence (0 % fait) »]. Sur la pause :
`save_state` avec `pause: true`, et propose un rappel unique à la date du rapport.

Sinon : `task_board` sans `tasks` donne l'état des tâches ; demande ce qui manque (tâches faites, jours-personnes, coûts
facturés, incidents), mets le tableau à jour, puis écris le document `rapport` : sommaire (4 à 6 phrases) ; état des tâches
du jalon ; efforts et coûts, prévus et réels ; jalons (prévu, estimé) ; risques ; enjeux et demandes de modification ;
prochaines actions. Chaque rapport est la version suivante du même document : sa copie de comparaison montre ce qui a changé
depuis le précédent. Puis la relecture indépendante (`independent_review`).

## 3. Valider le rapport (`valider-rapport`)

Donne le lien, **n'ouvre pas Word de toi-même**, puis un seul `clarify` : « Approuver le rapport V<n> », « Ouvrir dans Word
pour relire » (`open_file`, `card_wait`, `save_state` en pause), « Modifier : je décris les changements ici », « Pause : on
continue plus tard ». Après des commentaires ou un changement : `read_document`, version suivante, même question.

## 4. Décider (`decisions`)

Chaque demande de modification, chaque risque élevé et chaque dépassement au-delà de l'autorité de la personne chargée de
projet (charte) : une question `clarify`, avec les options, leur effet sur la portée, l'échéance et le coût, et ta
recommandation. Écris les décisions dans le document `registre` : demandes de modification (n°, demande, effet, décision,
qui, date), décisions sur les efforts et les risques, ce qui reste à préciser. Chaque suite à faire devient une tâche
(`task_board`). Rien à décider : dis-le dans le résumé de l'étape, sans nouvelle version du registre.

## 5. Approuver les livrables du jalon (`approbation`)

Compare chaque critère d'acceptation des tâches du jalon à ce qui est établi (rapport, registre). Montre en puces ce qui est
fait et ce qui reste, puis une seule question : « Approuver avec réserves : <suites ouvertes> » (recommandé s'il en reste),
« Approuver sans réserve », « Modifier : attendre <vérification> », « Rejeter ».

- « Approuver… » : `card_done` avec `gate` = la décision, `summary` et `audio`. Les réserves deviennent des tâches. L'outil dit
  quel jalon suit : continue avec sa première étape, ou propose une pause si ses travaux ne sont pas commencés.
- « Modifier » ou « Rejeter » : ne termine pas la carte ; `card_wait` avec ce qui est attendu.

## Fin de la phase

Après le dernier jalon : `phase_summary`, propose sa vidéo de présentation comme l'outil le demande (seulement les documents de cette phase ; l'usager approuve le scénario), puis `clarify` [« Passer à la clôture », « Pas maintenant »] ; `start_phase` avec
`"phase": 6` et le skill `cloture-projet`. L'outil refuse la clôture tant qu'un jalon reste ouvert. Si l'usager arrête
l'exécution plus tôt, c'est une décision à inscrire au registre, puis `milestones` avec les seuls jalons commencés.

## Journal

`5-realisation/userreference/<AAAAMMJJ>_REAL_Questions-Reponses_<Thème>.md`, thèmes `1-Travaux`, `2-Rapport`, `3-Decisions`,
`4-Approbation` ; dans chaque fichier, un titre « ## Jalon <n> » avant ses rondes. Le backlog n'est réécrit (version suivante)
que si l'usager le demande.

## Pièges

1. **Prendre un critère prévu pour un fait** : une tâche faite est celle que l'usager ou un document dit faite.
2. **Passer à la clôture après le premier jalon.**
3. **Oublier le tableau des tâches** : c'est lui qui nourrit le rapport ; mets-le à jour avant de l'écrire.
4. **Changer l'ordre des tâches sans le dire** : signale-le dans le résumé de l'étape.
