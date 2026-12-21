# Lire une fiche FO-STI-001 exportée en PDF

L'extraction texte du PDF du système de la STI mélange les colonnes. Remets chaque champ en place ainsi :

- **En-tête** : la date en haut à droite est la date de la fiche ; le numéro FI-NNNNN suit « Numéro ».
- **Bloc personnes** : une ligne mêle « Statut du flux de travail », « Personne promotrice » et « Service » ;
  les valeurs arrivent dans l'ordre statut, nom, service (ex. « Fiche approuvée <Nom> <Service> »).
  Les courriels suivent sur leurs propres lignes.
- **Situation actuelle** : le premier paragraphe est souvent coupé et inversé (fin de phrase avant le
  début). Reconstitue l'ordre logique sans changer les mots de l'usager.
- **Parties prenantes et qualification** : une seule ligne de tableau mêle les libellés et les valeurs.
  - Le service listé (souvent « Service des technologies de l'information ») est un champ du formulaire,
    pas forcément le bénéficiaire : demande-le à l'usager (thème 3-Besoin), recommande le service du
    promoteur.
  - « Clientèle(s) impactée(s) » (ex. Personnel non enseignant, Personne en situation de gestion) n'est pas
    dans le gabarit : reporte-la sous Parties prenantes.
  - La suite « Non Non Non Non » répond, dans l'ordre, à : cartographie, actif informationnel, obligation
    légale, approbation par la régie du rectorat. Garde la 4e comme ligne de plus dans le tableau de
    qualification.
- **Historique du flux** : lignes Actor / Actions / Date mélangées sur plusieurs pages. Refais une ligne par
  action (notification avec objet et destinataires, demande de modifications, approbation avec son
  commentaire), datée « jour J mois AAAA ». Les commentaires du promoteur (ex. volume croissant d'activités)
  sont une source réelle pour l'élément déclencheur de la situation actuelle : cite-les comme tels.
- Champs qui demandent souvent une ronde : titre qui nomme une solution (« LIMS… »), situation souhaitée qui
  impose un outil, difficultés sans contraintes ni risques, bénéfices sans chiffres.
