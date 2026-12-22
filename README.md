# Détection, suivi et isolation d'un joueur

À partir d'une vidéo de match et d'un clic sur un joueur, le programme suit ce joueur et produit :

- `joueur_isole.mp4` : une vidéo recadrée sur lui, avec le reste de l'image assombri ;
- `journal.csv` : son état et sa position à chaque image.

**État du projet : étape 3 sur 4.** La même chaîne traite le football, le basketball, le handball et le rugby. Elle retrouve un joueur qui sort du champ puis revient, et vérifie ses contacts avec les autres grâce à leur contour. Le rapport et le schéma d'architecture viennent ensuite.

## Utilisation avec Docker

Placez les vidéos aux emplacements indiqués dans `configs/`, puis lancez une seule commande :

```bash
docker compose up --build
```

Elle traite les quatre sports à la suite et range chaque vidéo isolée et son journal dans `sorties/<sport>/`. Si une vidéo manque, les autres sont quand même traitées, et l'erreur est affichée à la fin.

Les poids des modèles sont dans l'image. Une fois construite, elle fonctionne sans Internet. Elle utilise le processeur par défaut. Avec une carte NVIDIA, le calcul est bien plus rapide :

```bash
docker compose -f compose.yaml -f compose.gpu.yaml up --build
```

Pour choisir le joueur d'un sport :

```bash
docker compose run --rm suivi apercu configs/rugby.yaml
```

## Utilisation sans Docker

Il faut Python 3.11 ou plus récent et ffmpeg. Un GPU est conseillé. Sans GPU local, utilisez le notebook [`notebooks/colab_football.ipynb`](notebooks/colab_football.ipynb) dans Google Colab.

```bash
SAM2_BUILD_CUDA=0 pip install -r requirements.txt   # sans extension CUDA, inutile ici
python scripts/telecharger_sportsmot.py v_G-vNjfx1GGc_c008   # extrait d'essai
python -m suivi_joueur lancer configs/football.yaml
```

Pour choisir un autre joueur, réglez `cible.image` dans la configuration, puis lancez :

```bash
python -m suivi_joueur apercu configs/football.yaml
```

L'aperçu numérote les joueurs et affiche le point à recopier dans `cible.point`. Le texte de l'étiquette se règle avec `rendu.etiquette`. Les détections et les empreintes d'apparence sont gardées sur disque, donc changer de joueur ne les recalcule pas.

## Fonctionnement

| Module | Fichier | Rôle |
| --- | --- | --- |
| Détection | `detection.py` | RF-DETR repère les personnes |
| Suivi | `suivi.py` | BoT-SORT relie les détections et compense le mouvement de la caméra |
| Contour | `contour.py` | SAM 2.1 suit la silhouette d'un joueur dans une petite zone |
| Contacts | `contacts.py` | Corrige les numéros échangés pendant un contact ou une interruption |
| Apparence | `apparence.py` | OSNet résume l'aspect de chaque piste à partir de quelques vues dégagées |
| Arbitre | `arbitre.py` | Réunit les pistes d'un même joueur |
| Cible | `cible.py` | Transforme le clic en piste, puis donne un état par image |
| Journal | `journal.py` | Écrit le CSV |
| Rendu | `rendu.py`, `silhouette.py` | Recadre avec un mouvement lissé et assombrit tout sauf la silhouette |
| Étiquette | `etiquette.py` | Affiche un texte au-dessus du joueur sans cacher les autres, et un cercle à ses pieds |
| Mesure | `evaluation.py` | Compare le suivi à des annotations |

### Comment le contour évite les échanges

Quand deux joueurs se touchent, le suivi par boîtes peut échanger leurs numéros. SAM 2.1 suit donc leur silhouette d'avant à après le contact. Si la silhouette d'un joueur finit sur la piste d'un autre, les numéros sont corrigés. La même vérification a lieu quand une piste s'interrompt puis reprend. Seuls les contacts du joueur choisi sont vérifiés, pour ne pas passer du temps sur le public. Au-delà de 100 images, le contour n'est plus jugé fiable et rien n'est changé.

### Comment l'arbitre retrouve un joueur

Un joueur qui sort du champ revient avec un nouveau numéro de piste. L'arbitre compare toutes les pistes et réunit d'abord les deux qui se ressemblent le plus, puis recommence. Trois règles limitent les erreurs :

1. Deux pistes visibles en même temps sont deux joueurs différents.
2. Tous les joueurs sont traités ensemble. Une piste déjà attribuée à un coéquipier n'est plus disponible pour la cible.
3. Si un autre joueur ressemble presque autant, l'arbitre s'abstient et le joueur reste `PERDU`.

### États du journal

- `SUIVI` : le joueur est vu.
- `DOUTE` : il est vu, mais un autre joueur le chevauche.
- `MASQUE` : il disparaît brièvement ; sa position est interpolée.
- `PERDU` : aucune position fiable. Les colonnes de position sont vides et toute l'image est assombrie.
- `REACQUIS` : première image où l'arbitre le retrouve.

## Résultats sur le football

Mesures sur cinq extraits de SportsMOT (18 à 22 secondes, 720p), avec RF-DETR Medium. On simule un clic sur chaque joueur visible à la première image, puis on compte les images où le suivi est sur le bon joueur (IoU d'au moins 0,5).

| Extrait | Joueurs | Suivi seul | + arbitre | + contour | Transferts |
| --- | --- | --- | --- | --- | --- |
| `v_G-vNjfx1GGc_c008` | 12 | 76,0 % | 91,3 % | 91,3 % | 0 / 1 / 1 |
| `v_ITo3sCnpw_k_c010` | 12 | 42,9 % | 72,6 % | 75,8 % | 2 / 3 / 1 |
| `v_2QhNRucNC7E_c017` | 19 | 66,7 % | 86,8 % | 86,8 % | 0 / 2 / 2 |
| `v_i2_L4qquVg0_c009` (contrôle) | 17 | 53,6 % | 77,5 % | 77,5 % | 2 / 25 / 25 |
| `v_dw7LOz17Omg_c053` (contrôle) | 20 | 36,3 % | 52,8 % | 60,3 % | 9 / 20 / 16 |

« Transferts » compte les passages du suivi vers un autre joueur, dans l'ordre des trois colonnes précédentes. Le contour est mesuré avec le modèle `tiny`.

Les échanges durables sont les cas où une piste reste au moins 10 images sur un joueur, puis au moins 10 sur un autre. Sur les cinq extraits, le contour en répare 6 sur 7 et n'en crée aucun.

Les seuils ont été choisis sur les trois premiers extraits seulement. Les deux extraits de contrôle ont servi à corriger la règle du clic, mais pas les seuils. OSNet a été entraîné sur la partie « train » de SportsMOT ; ces extraits viennent de la partie « val ».

**Limites constatées :**

- **Joueurs très petits.** Dans `v_dw7LOz17Omg_c053`, ils mesurent 32 à 50 pixels de haut et plusieurs ne sont pas détectés à l'image du clic.
- **Clic sur un joueur caché.** S'il n'est pas détecté, le clic peut désigner le joueur devant lui. C'est la cause de 20 des 25 transferts de `v_i2_L4qquVg0_c009`. Il vaut mieux choisir une image où le joueur est dégagé.
- **Prudence de l'arbitre.** Quand deux coéquipiers se ressemblent trop, il laisse le joueur `PERDU` au lieu de deviner.

Sans arbitre, BoT-SORT et ByteTrack ont été comparés sur les trois premiers extraits : 61,9 % contre 57,5 % en moyenne, avec 2 transferts contre 6.

Pour refaire une mesure :

```bash
python -m suivi_joueur evaluer configs/football.yaml --annotations donnees/v_G-vNjfx1GGc_c008/gt.txt
```

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

## Données et licences

Les vidéos de match, les poids et les résultats ne sont pas dans le dépôt. [SportsMOT](https://github.com/MCG-NJU/SportsMOT) est réservé à un usage non commercial et ne peut pas être redistribué. RF-DETR (Nano à Large), SAM 2.1, trackers et reid sont sous licence Apache 2.0.
