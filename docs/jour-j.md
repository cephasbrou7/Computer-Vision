# Le jour J : des vidéos officielles au rendu

Les vidéos arrivent 48 heures avant la date limite (18 janvier 2027, minuit). Objectif : tout est prêt le 17 janvier au soir. Ces étapes ont été répétées le 27 décembre 2026 avec quatre vidéos de remplacement.

**Ne changez aucun réglage de suivi.** Le programme est figé, et ses scores ont été mesurés ainsi. Seuls changent la vidéo, le joueur, les seconds clics, le choix entre les deux vidéos au basketball et au rugby et les textes affichés.

## Avant l'arrivée des vidéos

- [ ] Sur l'ordinateur qui servira, lancer une fois `docker compose up --build`. La construction demande Internet, 5 Go de disque et environ 4 minutes. Elle évite toute surprise le jour J.
- [ ] Créer un dossier `poids/` à côté de `donnees/` et y copier `rugby.pth` (134 Mo), le détecteur entraîné sur le rugby. Il n'est pas sur GitHub. Sans lui, le programme ne fait que la version « actuel » du rugby.

## 1. Déposer les vidéos

- [ ] Copier les quatre vidéos dans `donnees/`, sans les renommer : le correcteur a les mêmes noms.
- [ ] Écrire chaque nom dans `configs/rendu/<sport>.yaml`, à la ligne `video`, **entre guillemets**. Les espaces, les accents et les apostrophes passent.
- [ ] Regarder chaque vidéo en entier. Noter les changements de caméra et les joueurs qui restent longtemps à l'image.

## 2. Choisir les joueurs

- [ ] Lancer l'aperçu pour les quatre sports :

  ```bash
  docker compose run --rm rendu apercu configs/rendu/football.yaml configs/rendu/basketball.yaml configs/rendu/handball.yaml configs/rendu/rugby.yaml
  ```
- [ ] Ouvrir `sorties/rendu/<sport>/planche.jpg` : une photo de chaque joueur, numérotée, prise au moment où il reste seul le plus longtemps. Un seul clic suffit, à n'importe quel moment de la vidéo : le joueur est ensuite suivi avant et après.
  - **Si le professeur désigne le joueur** : le retrouver sur la planche. S'il y est plusieurs fois, prendre la première photo.
  - **Si nous le choisissons** : prendre une des premières photos, avec un « suivi en tout » élevé. Écarter les arbitres, les entraîneurs et les soigneurs, qui sont aussi sur la planche.
- [ ] Vérifier sur la vidéo, à la seconde indiquée, que la photo montre bien le joueur voulu. S'il n'est sur aucune photo, `--seconde 3` montre tous les joueurs de ce moment, en vert ceux qui sont dégagés.
- [ ] Recopier **l'image et le point** de la photo dans `cible.image` et `cible.point`. Remplir `equipe`, `competition`, et `numero` seulement si le numéro se lit sans aucun doute : un numéro faux trompe le programme. Sans numéro, remplir `nom`, par exemple « Ailier bleu » : sans nom ni numéro, la vidéo n'a ni présentation ni étiquette.
- [ ] Choisir `coin` (`bas_gauche` ou `bas_droite`) : le côté où le joueur passe le moins à la fin.

## 3. Lancer le calcul

Compter environ une heure et quart sans carte graphique pour quatre extraits de 20 secondes, aperçus compris, puis une demi-heure pour l'étape 5. Ne pas lancer deux calculs à la fois. Le programme peut rester plusieurs minutes sans rien écrire après « Suivi en cours… » ou « Rendu en cours… » : c'est normal.

- [ ] Lancer, puis laisser l'ordinateur tranquille :

  ```bash
  docker compose up rendu
  ```

## 4. Regarder et corriger

- [ ] Regarder chaque `sorties/rendu/<sport>/joueur_isole.mp4` en entier, à côté de la vidéo d'origine. Est-ce toujours le même joueur ?
- [ ] **Au basketball, il y a deux vidéos à comparer** : `sorties/rendu/basketball/actuel/joueur_isole.mp4` et `sorties/rendu/basketball/coupe/joueur_isole.mp4`. `coupe` est la version du programme : sur douze matchs neufs, elle suit le bon joueur dans 84 % des images, contre 77 % pour `actuel`, l'ancien suivi. Regarder surtout les moments qui suivent un contact. Noter celle qui reste le plus longtemps sur le bon joueur ; à égalité, prendre `coupe`. Écrire ce choix dans `configs/rendu/basketball.yaml`, à la ligne `garder` (`actuel` ou `coupe`), puis relancer le basketball seul. La vidéo à rendre est alors `sorties/rendu/basketball/joueur_isole.mp4`. Tant que le choix n'est pas fait, l'étape 5 refuse le basketball.
- [ ] **Au rugby, il y a deux vidéos à comparer** : `sorties/rendu/rugby/actuel/joueur_isole.mp4` et `sorties/rendu/rugby/relais/joueur_isole.mp4`. Noter celle qui reste le plus longtemps sur le bon joueur ; à égalité, prendre `actuel`. Écrire ce choix dans `configs/rendu/rugby.yaml`, à la ligne `garder` (`actuel` ou `relais`), puis relancer le rugby seul (commande plus bas, une à trois minutes). La vidéo à rendre est alors `sorties/rendu/rugby/joueur_isole.mp4`. Tant que le choix n'est pas fait, l'étape 5 refuse le rugby.
- [ ] **Au rugby, regarder d'abord les moments à vérifier** dans la vidéo `actuel`. Le programme les affiche à la fin et les garde dans `sorties/rendu/rugby/a_verifier.txt`. À ces moments, un autre suivi montre un autre endroit : au moins un des deux se trompe, et rien ne dit lequel. La liste ne remplace pas la vidéo entière : elle manque les moments où tous les suivis se trompent ensemble.
- [ ] S'il est perdu alors qu'il est à l'image, ou si la vidéo passe sur un autre joueur : ajouter un second clic. Regarder le moment où il réapparaît, par exemple 8,5 secondes, lire le numéro de l'image et le point, puis écrire `rappels: [[image, x, y]]` :

  ```bash
  docker compose run --rm rendu apercu configs/rendu/rugby.yaml --seconde 8.5
  ```
- [ ] Relancer ce sport seul :

  ```bash
  docker compose run --rm rendu lancer configs/rendu/rugby.yaml
  ```
- [ ] Vérifier surtout les retours et les contacts. Pendant la répétition, le programme est passé au handball sur un adversaire qui portait le même numéro : « à vérifier » ne s'est affiché que quelques instants. Un second clic a tout réglé.
- [ ] Après trois essais sans succès, prendre un autre joueur.

## 5. Préparer le dossier à rendre

- [ ] Remplir `livrables/` avec les vidéos, les journaux et la page de présentation :

  ```bash
  docker compose run --rm --entrypoint python rendu scripts/page_rendu.py configs/rendu/football.yaml configs/rendu/basketball.yaml configs/rendu/handball.yaml configs/rendu/rugby.yaml
  ```
- [ ] Ouvrir `livrables/index.html` d'un double-clic et essayer les quatre sports.

## 6. Mettre les textes à jour

- [ ] `README.md` : retirer la phrase « Les vidéos officielles ne sont pas encore arrivées » et corriger « État du projet ».
- [ ] `livrables/LISEZMOI.md` : retirer la même phrase.
- [ ] `docs/rapport.md` : changer la date en haut, et ajouter une partie « Les quatre vidéos officielles ». Pour chaque sport : le joueur choisi, le nombre de seconds clics, la part des images où il est suivi (dernières lignes du calcul), ce qui a marché, ce qui a échoué. Au basketball et au rugby, dire que la vidéo a été choisie à l'œil entre deux suivis, et laquelle. Le dire quand le programme se trompe : l'analyse critique vaut 4 points.
- [ ] Pitch et fiche du jury : ajouter ces mêmes résultats.

## 7. Contrôler comme le correcteur, puis déposer

Le dépôt GitHub est public. Les vidéos rendues montrent les vidéos du professeur, et la page contient aussi les originales : elles vont donc dans une archive, pas sur GitHub, sauf s'il a donné son accord.

- [ ] Enregistrer le rendu dans une branche qui reste sur l'ordinateur (ne pas faire `git push`), puis créer l'archive :

  ```bash
  git switch -c rendu
  git add README.md docs configs livrables
  git add -f poids/rugby.pth   # seulement si le rugby garde « relais » : le correcteur en a besoin
  git commit -m "Rendu : quatre vidéos officielles"
  git archive --format=zip -o ../rendu.zip HEAD
  ```
- [ ] Regarder la taille de l'archive : 146 Mo pendant la répétition, environ 125 de plus avec `poids/rugby.pth`, trop pour un mail. Si le site de dépôt la refuse, la mettre sur un espace de partage privé (Google Drive, par exemple) et déposer le lien.
- [ ] Décompresser `rendu.zip` dans un dossier vide et vérifier qu'il contient :
  - [ ] les 4 vidéos `livrables/<sport>/joueur_isole.mp4`, qui se lisent ;
  - [ ] les 4 journaux `livrables/<sport>/journal.csv` ;
  - [ ] la page `livrables/index.html`, qui s'ouvre ;
  - [ ] `poids/rugby.pth`, si le rugby garde « relais » ;
  - [ ] `README.md`, `requirements.txt`, `Dockerfile` et `compose.yaml` ;
  - [ ] le schéma `docs/architecture.pdf` et le rapport `docs/rapport.md`.
- [ ] Dans ce dossier, lancer `docker compose up --build` et attendre la fin sans erreur.
- [ ] Déposer l'archive et le lien du dépôt GitHub le 17 janvier au soir.
