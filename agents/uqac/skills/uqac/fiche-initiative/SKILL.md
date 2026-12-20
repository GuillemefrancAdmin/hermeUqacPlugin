---
name: fiche-initiative
description: "Rédiger la nouvelle version de la fiche d'initiative d'un projet UQAC (formulaire FO-STI-001), à partir d'une idée ou d'une fiche existante, après des rondes grill-me."
version: 0.1.0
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

Demande à l'usager : « Avez-vous une idée de projet à décrire, ou une fiche d'initiative existante ? »

- **Une idée** (texte libre) : garde ses mots. Tous les champs du gabarit restent à établir.
- **Une fiche existante** (PDF, Word, Markdown ou texte collé) : lis-la en entier. Reporte chaque
  champ dans le gabarit. Dresse la liste des champs vides, vagues ou contradictoires : ce sont les
  premières questions. Garde son numéro (FI-NNNNN) et son historique du flux.

## 2. Comprendre le besoin (skill grill-me)

Charge le skill `grill-me` et suis-le : des rondes numérotées, en français, chaque question avec ta
réponse recommandée, dans l'ordre des dépendances. Pose autant de rondes qu'il le faut.

Les questions couvrent les champs du gabarit :

| Champ | Ce qu'il faut établir |
|---|---|
| Titre | Un titre court qui nomme le besoin, pas la solution. |
| Personne promotrice | Le directeur ou la directrice du service qui porte l'initiative, son service et son courriel. |
| Personne mandataire | Qui mènera le travail, et son courriel. |
| Personne initiatrice | Qui a soumis l'idée, et son courriel (souvent l'usager). |
| Situation actuelle | Ce qui existe aujourd'hui et ce qui déclenche l'initiative. |
| Difficultés rencontrées | Les problèmes concrets, et les contraintes ou risques à considérer. |
| Situation souhaitée | Le résultat visé, sans imposer de solution. |
| Bénéfices | Les gains attendus ; mesurables quand c'est possible (coûts, temps, sécurité, conformité). |
| Parties prenantes | Les services de l'UQAC qui en bénéficient. |
| Cartographie du processus | Existe-t-elle ? Oui ou Non. |
| Maintien d'un actif informationnel | Oui, Non ou Partiellement. |
| Obligation légale ou réglementaire | Oui ou Non ; si Oui, quelle loi ou quel règlement. |

Règles :
- Ne demande jamais ce que tu peux trouver : la fiche fournie, Projects Hub, le notebook SourceBook
  du projet, Memory Wiki.
- Ne devine jamais un nom, un courriel ou une date. Ce qui reste inconnu sera « À préciser ».
- « vas-y » : adopte toutes tes recommandations restantes comme réponses.
- Arrête quand chaque champ a une réponse claire, ou est assumé « À préciser » par l'usager.

Avant de rédiger, fais la synthèse de grill-me : chaque champ et sa réponse, puis ce qui reste « À
préciser ». Demande : « On rédige la fiche ? »

## 3. Rédiger la nouvelle version

1. Lis le gabarit `templates/fiche-initiative.md`, dans le dossier de l'agent.
2. Remplace chaque `{{…}}`. Supprime le commentaire d'en-tête et les lignes « > Agent : ».
3. En-tête :
   - **Date** : la date du jour (JJ/MM/AAAA).
   - **Numéro** : celui de la fiche existante ; sinon « À attribuer » (le système de la STI l'attribue).
   - **Statut du flux de travail** : « Brouillon ».
4. Texte : en français, phrases courtes, uniquement ce que l'usager a dit ou ce que tu as trouvé dans
   une source réelle. Un fait de ta mémoire est marqué [non vérifié].
5. **Historique du flux** : pour une fiche existante, garde ses lignes et ajoute la tienne ; pour une
   idée, une seule ligne : « Rédaction de la version V<n> par l'agent uqac », avec la date du jour.

## 4. Enregistrer

- Nom : `FI_<AAAAMMJJ>_<Titre-court>_V<n>.md`, par exemple `FI_20261220_Evaluation-VMware_V1.md`.
  `<n>` est la version suivante ; n'écrase jamais une version précédente.
- Dossier : `1-fiche-initiative/` du projet UQAC (le dossier dont l'`AGENTS.md` porte « Type : UQAC »).
  Après `/uqac newProject`, c'est le projet qui vient d'être créé. Sans projet, propose `/uqac newProject`.
- Les réponses aux rondes grill-me vont dans `0Commun/correspondance/` du projet.
- Montre la fiche complète dans la conversation.

## 5. Faire approuver

Demande avec `clarify`, choix exactement [« Approuver », « Modifier », « Rejeter »] :

- **Approuver** : la fiche est prête à être soumise dans le système de la STI (formulaire FO-STI-001) ;
  c'est l'usager qui la soumet. Dans l'`AGENTS.md` du projet, passe « Phase courante » à
  « 2 · Dossier d'opportunité ». Propose la phase suivante.
- **Modifier** : demande ce qu'il faut changer (une ronde grill-me au besoin), puis rédige la version
  suivante (V<n+1>) et redemande l'approbation.
- **Rejeter** : le projet est en pause. Propose d'enregistrer la décision et sa raison dans Memory Wiki.

## Pièges

1. **Inventer** un nom, un courriel, une date ou un chiffre. Écris « À préciser » et pose la question.
2. **Imposer une solution** dans la situation souhaitée : elle décrit le résultat, pas le moyen.
3. **Redemander** ce que la fiche existante dit déjà.
4. **Écraser** une version : chaque rédaction est un nouveau fichier V<n>.
5. **Rédiger trop tôt** : pas de fiche avant la synthèse et le « On rédige ? » de l'usager.
6. **Changer le statut** au-delà de « Brouillon » : l'approbation officielle se fait dans le système de la STI.

## Vérification

- [ ] Chaque champ du gabarit est rempli ou marqué « À préciser »
- [ ] Aucun nom, courriel, date ou chiffre inventé
- [ ] La situation souhaitée ne nomme pas de solution
- [ ] Le fichier est une nouvelle version, au bon nom, dans le bon dossier
- [ ] La fiche a été montrée à l'usager et sa décision (Approuver, Modifier, Rejeter) est connue
