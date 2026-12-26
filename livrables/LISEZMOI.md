# Vidéos et journaux à rendre

Un dossier par sport, avec `joueur_isole.mp4` et `journal.csv`. Les vidéos officielles ne sont pas encore arrivées : ces dossiers n'existent pas encore.

Après avoir lancé le programme et regardé les vidéos dans `sorties/`, copiez-les ici :

```bash
docker compose run --rm suivi livrer configs/football.yaml configs/basketball.yaml configs/handball.yaml configs/rugby.yaml
```

Pour les présenter aussi dans une page, qui s'ouvre d'un double-clic sur `index.html` (les fichiers qu'elle lit sont dans `page/`) :

```bash
docker compose run --rm --entrypoint python suivi scripts/page_rendu.py configs/football.yaml configs/basketball.yaml configs/handball.yaml configs/rugby.yaml
```

Git garde ce dossier, contrairement à `sorties/` et à `donnees/`.
