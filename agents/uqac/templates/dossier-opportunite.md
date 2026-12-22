<!--
Gabarit du dossier d'opportunité UQAC — « Dossier d'opportunité allégé » du Secrétariat du Conseil du trésor
(guide de rédaction et exemple de novembre 2026). Les {{…}} sont les champs de l'outil write_dossier ; les lignes
« > Agent : » sont des consignes pour l'agent et ne figurent pas dans le dossier rédigé. Ne jamais inventer un nom,
une date, un montant ou un chiffre : ce qui n'est pas connu reste « À préciser » et devient une question.
Le document Word est produit par l'outil (templates/dossier-opportunite.docx) : les tableaux, leurs totaux et
leurs pourcentages sont calculés par l'outil à partir des parts que tu donnes.
Visé : 15 pages au plus.
-->

# Dossier d'opportunité

| | |
|---|---|
| **Projet** | {{titre}} — le titre de la fiche d'initiative approuvée |
| **Code du projet** | {{code_projet}} — « À attribuer » tant que le SIGRI ne l'a pas donné |
| **Date / Version / Statut** | posés par l'outil (date du jour, V<n>, « Brouillon ») |
| **Organisme** | Université du Québec à Chicoutimi (UQAC), par défaut |
| **Approuvé par / le** | {{approuve_par}}, {{approuve_le}} — « À préciser » jusqu'à l'approbation |

## Historique des versions — {{historique}}

> Agent : une ligne par version : version, description, date, contributeur. Ta ligne a le contributeur
> « agent uqac » ; l'outil lui donne le bon numéro de version.

## 1. Description des besoins d'affaires

### 1.1. Contexte du projet — {{contexte}}, {{donnees}}
> Agent : la mission de l'UQAC en lien direct avec la demande, la situation, le bien-fondé du changement et la
> nécessité de l'investissement ; la contribution aux priorités (plan stratégique de l'UQAC, orientations
> gouvernementales), avec des données mesurables quand elles existent. **donnees** : la nature des données
> touchées (administratives, de recherche, renseignements personnels…) et leur sensibilité, à un niveau sommaire ;
> une EFVP sera requise s'il y a des renseignements personnels.

### 1.2. Critères d'autorisation du projet — {{criteres}}, {{criteres_note}}
> Agent : **criteres** a trois clés, chacune « Oui — <justification> » ou « Non » : **loi** (loi, règlement ou
> orientation gouvernementale), **benefices** (bénéfices démontrables), **desuetude** (désuétude d'un actif
> informationnel, le statu quo étant un risque majeur pour la continuité). Au moins un « Oui ». **criteres_note** :
> pourquoi les façons de faire doivent changer, et les systèmes actuels touchés.

### 1.3. Problématique à résoudre — {{problematique}}
> Agent : l'état actuel, les problèmes, les enjeux et les risques ; les hypothèses, contraintes et dépendances.
> Pourquoi il faut changer la situation actuelle. Une liste, un problème par élément, avec ses conséquences.

### 1.4. Besoins d'affaires — {{besoins}}, {{clientele}}, {{approche}}
> Agent : les besoins et exigences d'affaires (dont la sécurité de l'information et la protection des
> renseignements personnels) qui influencent la solution ; regroupés par client, employé, organisation.
> **clientele** : un tableau {categorie, precisions} avec les nombres (ex. « 40 techniciens »).
> **approche** : comment les besoins ont été établis (ateliers, sondages, analyse des processus…) et comment ils
> seront validés à la planification.

### 1.5. Situation souhaitée — {{situation_souhaitee}}, {{contexte_technologique}}
> Agent : l'état futur visé, à haut niveau, **sans choisir la solution** : capacités à mettre en place, services
> et clientèles touchés, résultats attendus. **contexte_technologique** : actifs informationnels concernés, liens
> avec l'existant, infonuagique ou fournisseurs envisagés, données et sécurité — à un niveau préliminaire.

### 1.6. Portée globale du projet — {{portee_inclus}}, {{portee_exclus}}, {{dependances}}
> Agent : ce qui est inclus (services, processus, systèmes, clientèles, unités, partenaires ; retrait de
> solutions existantes ; conversion ou migration des données) et ce qui est exclu, en listes. **dependances** :
> autres initiatives, tiers, services externes, infonuagique ; pour un grand projet, le découpage en projets ou
> en livraisons.

## 2. Présentation des solutions possibles

### 2.1. Liste d'initiatives comparables — {{initiatives}}
> Agent : {nom, description, cout, duree} : des initiatives semblables d'autres organismes publics (universités,
> ministères), avec le potentiel de mutualisation. Une initiative qui vient de ta mémoire, sans source, est
> marquée « [non vérifié] » ; jamais de coût ni de durée inventés (« À préciser »).

### 2.2. Liste des scénarios de solution retenus pour analyse — {{scenarios}}, {{scenarios_note}}
> Agent : {nom, description, retenu} : toutes les options envisageables, y compris celles écartées avec leur
> raison (« Non — <raison> »). Toujours le **statu quo** (« Oui (référence) ») : il sert de base de comparaison.
> Options du guide : modernisation de l'existant ; réutilisation d'une solution d'un autre organisme public ;
> service commun gouvernemental ; développement sur mesure ; acquisition d'une solution du marché ; logiciel
> libre ; solution infonuagique ; collaboration interorganisme ; solution hybride.

## 3. Échéancier, budget et bénéfices du projet

### 3.1. Échéancier envisagé — {{duree_planification_mois}}, {{duree_execution_mois}}
> Agent : en mois : la planification (un nombre) et l'exécution ([min, max]), selon la solution la plus longue.
> L'outil calcule la durée globale.

### 3.2. Budget envisagé — {{budget_execution_k}}
> Agent : la fourchette de l'exécution en k$ ([min, max]). La planification vient du tableau 4.3 et l'outil
> calcule le coût total : ne les répète pas.

### 3.3. Bénéfices attendus — {{benefices}}
> Agent : une liste, regroupée (amélioration des services, bénéfices financiers), qui découle des besoins et de
> la situation souhaitée ; mesurable quand c'est possible. La démonstration détaillée vient au dossier d'affaires.

## 4. Phase de planification du projet

### 4.1. Échéancier de la phase de planification — {{debut_planification}}, {{jalons}}
> Agent : le mois et l'année du début, la durée ; **jalons** : de deux à quatre jalons stratégiques
> {description, debut, fin} (AAAA-MM-JJ), vérifiables (consultation, avis d'intérêt, validation des besoins,
> preuve de concept, rédaction du dossier d'affaires).

### 4.2. Efforts des ressources (jours-personnes) — {{efforts}}
> Agent : {mise_en_oeuvre, gestion_projet, gestion_risques}, chacun {internes, externes}. L'outil calcule les
> totaux, les pourcentages et les ratios internes / externes.

### 4.3. Budget de la phase de planification (k$) — {{budget}}, {{reserves_justification}}
> Agent : {mise_en_oeuvre, gestion_projet, gestion_risques, aleas, imprevus}, chacun {remuneration,
> ressources_externes, impartition, acquisition}. Aléas : risques connus ; imprévus : risques inconnus.
> **reserves_justification** : le pourcentage des réserves et ce qui le fonde.

### 4.4. Répartition annuelle par contributeur (k$) — {{repartition}}, {{capitalisation}}
> Agent : {annees: [au plus 4, ex. « 2027-2028 » (l'année financière de l'UQAC va du 1er mai au 30 avril)],
> contributeurs: [{nom, investissements: [par année], depenses: [par année]}]}. Le total doit égaler le grand
> total de 4.3 : l'outil le vérifie. **capitalisation** : ce qui est capitalisable ou non.
