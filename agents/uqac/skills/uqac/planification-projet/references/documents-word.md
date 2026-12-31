# Les documents Word des phases 4 à 6

Ces phases n'ont pas de gabarit ni d'action `write_*` : écris le document avec python-docx, puis donne-le à garder à
`uqac_project` `save_document`.

1. `{"action": "save_document", "project": …, "document": <sorte>}` sans `path` : l'outil dit la version à écrire (V<n>).
   Sortes : `charte`, `architecture`, `backlog` (phase 4), `rapport`, `registre` (phase 5), `fermeture` (phase 6).
2. Écris un script python dans ton dossier de travail (jamais dans le projet) et lance-le avec
   `uv run -q --no-project --with python-docx python <script>`. Sous Windows, donne-lui des chemins Windows : python ne lit
   pas `/tmp`.
3. `save_document` avec `path` = ce fichier et, à la première version, `short_title` (2 à 4 mots). L'outil le nomme
   `<CODE>_<AAAAMMJJ>_<Titre-court>_V<n>.docx`, ne remplace jamais une version et fait la copie de comparaison à partir de
   la V2. Il refuse un document où la version V<n> n'est pas écrite.

Style : Calibri 11, tableaux « Table Grid » à première ligne en gras, « List Bullet » pour les puces, vrais styles de titre
(« Heading 1 », « Heading 2 ») : la page UQAC Projets lit les titres et les tableaux.

Toujours au début : le tableau d'identification avec les lignes « Version » et « Statut » (« Brouillon »), puis le titre
« Historique des versions » et son tableau Version, Description, Date, Contributeur (« agent uqac »). Une nouvelle version
garde les lignes d'avant et ajoute la sienne.

Pour relire un document (texte, tableaux, commentaires de l'usager, suivi des modifications) : `read_document` avec
`document` (la dernière version) ou `path`.

## Faits

Écris seulement ce qu'une source donne : un document approuvé, une réponse, un fichier de l'usager. Le reste est
« À préciser », ou « déduit : <calcul> » quand tu l'as calculé. Un critère d'acceptation prévu n'est pas un fait
accompli : ne l'écris pas comme réalisé. Fais les totaux et les écarts avec un outil, pas de tête.

## Données fictives (projet de test)

Quand l'usager demande de simuler un état futur, prends ses chiffres tels quels et mets « DONNÉES FICTIVES » en rouge en
tête de chaque document et dans chaque résumé, avec la date fictive. Les décisions du comité qu'il joue sont « simulées ».
