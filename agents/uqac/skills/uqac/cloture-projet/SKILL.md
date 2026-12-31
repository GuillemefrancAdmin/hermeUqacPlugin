---
name: cloture-projet
description: "Fermer un projet UQAC (phase 6 du processus LGGRI) : faire approuver les livrables finaux, rédiger en Word le rapport de fermeture et le bilan (résultats, écarts, coûts réels, bénéfices, leçons apprises), puis clore officiellement le projet avec l'usager."
version: 0.1.0
author: "GuillemefrancAdmin"
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [uqac, lggri, cloture, bilan, gestion-de-projet]
    related_skills: [planification-projet, realisation-projet, grill-me]
---

# Clôture et bilan d'un projet UQAC (phase 6)

## Quand l'utiliser

- Le dernier jalon de la réalisation est approuvé et `start_phase` 6 est fait.
- `/uqac resume` sur un projet dont la « Phase courante » est « 6 · Clôture et bilan ».

## Le tableau kanban de la phase

| Ordre | Clé | Étape | Terminée quand |
|---|---|---|---|
| 1 | `livrables` | 1. Livrables finaux | L'usager a approuvé les livrables finaux. |
| 2 | `redaction` | 2. Rapport de fermeture et bilan | Le rapport est enregistré en Word. |
| 3 | `approbation` | 3. Clore le projet | L'usager a approuvé la fermeture. |

Les cartes 1 et 3 sont des étapes d'approbation (`card_done` avec `gate` = la décision, `summary` et `audio`) ; la carte 2 se
termine par le passage d'étape. Documents Word : `references/documents-word.md` du skill `planification-projet`.

## 1. Livrables finaux (carte `livrables`)

1. Relis avec `read_document` la charte (critères d'acceptation, clôture), le backlog, le dernier rapport et le registre, et
   l'état des tâches (`task_board`).
2. Une ronde `clarify` sur ce qui manque : critères remplis, retrait de l'ancien outil, annonce aux usagers, remise à
   l'exploitation et son responsable, accompagnement après la mise en service.
3. Montre jalon, livrable, fin prévue, fin réelle et état, puis demande [« Approuver les livrables finaux », « Approuver avec
   réserves : <suites> », « Modifier : <ce qui manque> », « Pause : on continue plus tard »]. « Modifier » : ne termine pas la
   carte.

## 2. Rapport de fermeture et bilan (carte `redaction`)

1. Une ronde sur ce qui manque au bilan : usage des réserves, coût réel de la planification, qui mesure les bénéfices et
   quand, leçons apprises (`multi_select`, en plus de celles déjà données), sort de chaque risque.
2. Rédige le document `fermeture` selon `references/rapport-fermeture.md`, puis `save_document`.
3. Relecture indépendante (`independent_review`), corrections, puis le passage d'étape.

Le modèle du SCT est dans le SIGRI et n'est pas publié : ne prétends pas l'avoir suivi, dis-le dans le document et à
l'usager. S'il en fournit une copie, suis-la.

## 3. Clore le projet (carte `approbation`)

Donne le lien, **n'ouvre pas Word de toi-même**, puis un seul `clarify` : « Approuver : clore officiellement le projet »,
« Ouvrir dans Word pour relire » (`open_file`, `card_wait`, `save_state` en pause), « Modifier : je décris les changements
ici », « Pause : on continue plus tard ». Après des commentaires ou un changement : `read_document`, version suivante, même
question. « Approuver » : `card_done`, `phase_summary`, propose sa vidéo de présentation comme l'outil le demande (seulement les documents de cette phase ; l'usager approuve le scénario), puis `save_state` (« Projet clos », et la date de mesure des
bénéfices comme prochaine action). La page montre « Projet terminé ».

## Journal

`6-cloture/userreference/<AAAAMMJJ>_CLOT_Questions-Reponses_<Thème>.md`, thèmes `1-Livrables`, `2-Bilan`, `3-Approbation`.

## Pièges

1. **La rémunération interne n'est pas facturée** : estime-la (jours-personnes × taux du dernier rapport), marque-la
   « déduit », et ne compte pas deux fois un dépassement déjà payé par la réserve.
2. **Les bénéfices se mesurent souvent des mois après** : « À préciser (mesure au <date>) », avec la personne qui mesure.
3. **Embellir le bilan** : un écart se nomme, avec sa cause et le seuil d'autorité qu'il respecte ou non.
