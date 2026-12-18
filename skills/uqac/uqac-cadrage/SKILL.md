---
name: uqac-cadrage
description: "Mène le cadrage (grill) d'un projet UQAC : rondes de questions à choix lettrés, réponses sauvegardées, rapport de clarté sur les points fixes."
version: 0.1.0
author: GuillemefrancAdmin
license: MIT
metadata:
  hermes:
    tags: [UQAC, cadrage, grill, projet]
    related_skills: [uqac-setup]
---

# Cadrage d'un projet UQAC

## Repérer le projet

- Les projets viennent de Projects Hub. Un projet est UQAC quand l'en-tête de son `AGENTS.md` porte « Type : UQAC ».
- Les questions sont dans un fichier `*CadrageQuestions*V<n>.md` dans le dossier du projet ; la version la plus haute est la courante. Sans fichier, la première ronde crée `cadrageQuestionsV0.1.md`.
- Les réponses sont écrites dans `0Commun/correspondance/<aaaammjj>ReponsesCadrage.md` quand un dossier `0Commun/` existe au-dessus du fichier de questions, sinon dans `<base>Reponses.md` à côté du fichier de questions.

## Mener une ronde

1. Lis le fichier de questions courant et les réponses déjà données. Repère les points fixes encore flous : type, but, inclus, exclus, public, contraintes, échéance, livrable, sources.
2. Pose **au plus 5 questions**, numérotées, en français, uniquement sur des points flous.
3. Chaque question a **2 à 4 choix lettrés (A–D)** et **une lettre recommandée**, avec une phrase qui justifie la recommandation.
4. Écris la ronde dans le fichier de questions de la version suivante (V0.1 → V0.2, etc.), sans réécrire les versions précédentes.
5. Quand l'utilisateur répond, enregistre chaque réponse (lettre ou texte libre de 2000 caractères au plus) dans le fichier de réponses, une ligne par question.
6. « vas-y » : adopte toutes tes recommandations restantes et enregistre-les comme réponses.

## Terminer

- Le cadrage est terminé quand les neuf points fixes ont une réponse claire.
- Fais alors un rapport de clarté : chaque point fixe, sa réponse, et ce qui reste ouvert.
- Propose ensuite : les décisions durables dans Memory Wiki, les sources dans le notebook SourceBook du projet, et le travail à faire en cartes Kanban.
