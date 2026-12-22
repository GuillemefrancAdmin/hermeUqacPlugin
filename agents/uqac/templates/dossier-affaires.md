<!--
Gabarit du dossier d'affaires UQAC — « Dossier d'affaires allégé » du Secrétariat du Conseil du trésor (guide de
rédaction et exemple de novembre 2026). Les {{…}} sont les champs de l'outil write_affaires ; les lignes
« > Agent : » sont des consignes pour l'agent et ne figurent pas dans le dossier rédigé. Ne jamais inventer un nom,
une date, un montant ou un chiffre : ce qui n'est pas connu reste « À préciser » et devient une question.
Le document Word est produit par l'outil (templates/dossier-affaires.docx) : les tableaux, leurs totaux, leurs
pourcentages et la gravité des risques sont calculés par l'outil à partir des parts que tu donnes.
Visé : 25 pages au plus, sans les annexes (les documents détaillés vont en annexe, hors du .docx).
Le dossier d'affaires reprend et précise le dossier d'opportunité approuvé : il choisit la solution.
-->

# Dossier d'affaires

| | |
|---|---|
| **Projet** | {{titre}} — le titre du dossier d'opportunité approuvé |
| **Code du projet** | {{code_projet}} — celui du SIGRI, sinon « À attribuer » |
| **Date / Version / Statut** | posés par l'outil (date du jour, V<n>, « Brouillon ») |
| **Organisme** | Université du Québec à Chicoutimi (UQAC), par défaut |
| **Approuvé par / le** | {{approuve_par}}, {{approuve_le}} — « À préciser » jusqu'à l'approbation |

## Historique des versions — {{historique}}
> Agent : {version, description, date, contributeur} ; ta ligne a le contributeur « agent uqac », l'outil la
> numérote.

## Acronymes et abréviations — {{acronymes}}
> Agent : {sigle, signification} pour chaque sigle employé dans le dossier (l'outil les trie).

## 1. Description des besoins d'affaires

### 1.1. Contexte du projet — {{contexte}}
> Agent : la mission de l'UQAC en lien direct avec la demande, la situation, le bien-fondé du changement et la
> nécessité de l'investissement ; la contribution aux priorités (plan stratégique, orientations
> gouvernementales), avec des données mesurables. Reprend le 1.1 du DO, mis à jour par la planification.

### 1.2. Critères d'autorisation du projet — {{criteres}}, {{criteres_note}}
> Agent : comme au DO : {loi, benefices, desuetude}, chacun « Oui — <justification> » ou « Non », au moins un
> « Oui ». **criteres_note** : le lien démontré (obligation, bénéfices, désuétude), pourquoi les façons de faire
> doivent changer, les systèmes actuels touchés.

### 1.3. Problématique à résoudre — {{problematique}}
> Agent : l'état actuel, les problèmes, enjeux et risques ; hypothèses, contraintes, dépendances. Une liste.

### 1.4. Besoins d'affaires — {{besoins}}, {{approche}}
> Agent : besoins et exigences d'affaires (dont sécurité de l'information et renseignements personnels),
> regroupés par client, employé, organisation ; les éléments essentiels (produit minimum viable), importants et
> souhaitables. **approche** : comment ils ont été établis (ateliers, sondages, analyses de la planification).

### 1.5. Portée globale et exclusions — {{portee_inclus}}, {{exclusions}}, {{evolutions}}
> Agent : **portee_inclus** : capacités, processus, données, composantes, retrait de solutions existantes,
> conversion des données, usage de l'IA s'il y a lieu (une liste). **exclusions** : {element, projet (qui le
> prend en charge, ou « — »), etat (réalisé, en cours, à venir)}. **evolutions** : pistes futures, sans
> engagement.

### 1.6. Échéancier du projet — {{duree_planification_mois}}, {{duree_execution_mois}}, {{debut_execution}}, {{echeancier_facteurs}}, {{jalons}}
> Agent : durées en mois (un nombre chacune) : l'outil calcule la durée totale. **debut_execution** : une phrase
> avec le mois et l'année du début de l'exécution. **echeancier_facteurs** : incertitudes, méthode d'estimation,
> dépendances, appels d'offres, autorisations (DPI, Conseil du trésor). **jalons** : de 4 à 8 jalons stratégiques
> de l'exécution {description, debut, fin} en AAAA-MM-JJ (contrat signé, projet pilote, mise en service,
> migration des données…).

### 1.7. Parties prenantes — {{parties_prenantes}}, {{beneficiaires}}
> Agent : **parties_prenantes** : {partie, roles (liste)} : promoteur, dirigeant de l'information, comités,
> chargé de projet, responsable de la sécurité, de la gestion des risques, des bénéfices, équipe, fournisseur.
> **beneficiaires** : {categorie, precisions} avec les nombres.

### 1.8. Gestion du changement — {{gestion_changement}}
> Agent : la stratégie et ses moyens : plan de communication, de formation, soutien à la clientèle, lien avec
> les risques.

## 2. Solutions analysées

### 2.1. Liste des solutions envisagées — {{initiatives}}, {{solutions}}, {{solutions_note}}
> Agent : **initiatives** : {nom, description, mutualisation}, chacune avec sa source (notebooks SourceBook).
> **solutions** : {nom, adequation, cout_k, recurrence_k, duree_mois, externes_pct, avantages, inconvenients,
> recommandee (true pour une seule)} : toutes les options analysées, dont le **statu quo** et celles retenues au
> DO ; coût = total de l'exécution en k$, récurrence = coût annuel moyen d'exploitation, durée = exécution en
> mois, externes = % des efforts. **solutions_note** : les critères de comparaison et pourquoi, l'infonuagique et
> le mode d'hébergement de chaque option, les enjeux de sécurité et de renseignements personnels.

### 2.2. Solution recommandée — {{solution_recommandee}}, {{services_communs}}, {{sodng}}
> Agent : la solution, les facteurs du choix et les preuves (faisabilité, maîtrise de la technologie, capacité,
> coûts, risques, bénéfices, lois et orientations, infonuagique — décret 2026-02, sécurité — décret 1514-2021) ;
> tout écart aux orientations, justifié. **services_communs** : {service, utilise (true/false), justification}.
> **sodng** : les sources officielles de données mises en place ou utilisées, sinon « Aucune ».

### 2.3. Résultats attendus — {{resultats}}, {{objectifs}}
> Agent : la situation cible et comment la solution produit les résultats. **objectifs** : {objectif, resultats,
> moyens} (ex. « Réduire le volume d'impression » → « Réduction du coût du papier » → « a) … b) … »).

### 2.4. Bénéfices attendus et indicateurs — {{benefices}}, {{materialisation}}
> Agent : **benefices** : une liste ; chacun mesurable (indicateur, valeur initiale, cible), amélioration des
> services ou financier. Sans bénéfice démontré, pas d'autorisation. **materialisation** : le suivi sur un an
> d'exploitation et jusqu'à 5 ans après la fin : quels bénéfices, fréquence, méthode, responsable.

## 3. Gestion de projet et des risques

### 3.1. Mode de gouvernance — {{gouvernance}}
> Agent : la structure (acteurs, rôles), les instances (mandat, composition), les mécanismes de suivi et de
> reddition de comptes, la prise en compte de la sécurité et des renseignements personnels.

### 3.2. Risques et mesures d'atténuation — {{risques_demarche}}, {{risques}}
> Agent : **risques_demarche** : comment les risques sont identifiés, évalués et suivis. **risques** : {titre,
> probabilite, impact, mesures, probabilite_residuelle, impact_residuel}, de 1 à 4 ; l'outil calcule la gravité
> (P × I) et son niveau. Couvrir : légal, organisationnel, ressources, budget, sécurité et renseignements
> personnels, technologie, acquisition.

## 4. Efforts requis

### 4.1. Efforts des ressources (jours-personnes) — {{efforts}}, {{efforts_note}}
> Agent : {planification: {mise_en_oeuvre, gestion_projet, gestion_risques} (efforts réels), execution:
> {mise_en_oeuvre, gestion_projet, gestion_risques, gestion_changement}, chacun {internes, externes} ;
> personnes: {internes, externes} (nombre de personnes de l'exécution)}. L'outil calcule les totaux, les % et les
> ratios. Inclure les efforts de sécurité de l'information.

## 5. Informations financières

### 5.1. Coût total par phase (k$) — {{couts}}, {{couts_hypotheses}}
> Agent : {planification: {mise_en_oeuvre, gestion_projet, gestion_risques} (montants réels), execution:
> {mise_en_oeuvre, gestion_projet, gestion_risques, gestion_changement, aleas, imprevus}}, chacun {remuneration,
> ressources_externes, impartition, acquisition}. Réserves de 15 % à 20 % du coût d'exécution avant réserves (l'outil
> le vérifie). **couts_hypotheses** : hypothèses et méthode d'estimation, nouveaux contrats ou ressources en
> place, impartition, usage des acquisitions, choix du % de réserve.

### 5.2. Répartition annuelle par contributeur (k$) — {{repartition}}, {{capitalisation}}
> Agent : {annees: [au plus 5, ex. « 2027-2028 » — l'année financière de l'UQAC va du 1er mai au 30 avril],
> planification: [{nom, investissements, depenses}], execution: [{nom, investissements, depenses}]}. Chaque phase
> doit égaler son total de 5.1 (l'outil le vérifie). **capitalisation** : ce qui est capitalisable ou non, par
> phase.

### 5.3. Incidence budgétaire (k$) — {{incidence}}, {{incidence_note}}
> Agent : {annees: [jusqu'à 8, la dernière peut être « Années ultérieures »], amortissement_actuelle,
> amortissement_nouvelle, recurrence_actuelle, recurrence_nouvelle: [par année]}. **incidence_note** : les
> fonds pour l'exploitation (budget de fonctionnement suffisant ou rehaussement), les éléments des coûts
> récurrents et leurs hypothèses (abonnements, ressources, indexation).

### 5.4. Montage financier (k$) — {{montage}}, {{montage_note}}
> Agent : {annees: [au plus 4], sources: [{nom, groupe (« gouvernement » ou « autre »), investissements: [par
> année], depenses: [par année]}]}. Le grand total doit égaler le coût total du projet (l'outil le vérifie).
> **montage_note** : les démarches de financement.
