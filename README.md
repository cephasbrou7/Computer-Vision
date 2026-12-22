# Détection, suivi et isolation d'un joueur

À partir d'une vidéo de match et d'un clic sur un joueur, le programme suit ce joueur et produit :

- `joueur_isole.mp4` : une vidéo recadrée sur lui, avec le reste de l'image assombri ;
- `journal.csv` : son état et sa position à chaque image.

**État du projet : étape 1 sur 4.** La chaîne complète fonctionne sur le football. L'arbitre d'identité, les trois autres sports et Docker viennent ensuite.

## Utilisation

Il faut Python 3.11 ou plus récent et ffmpeg. Un GPU est conseillé. Sans GPU local, utilisez le notebook [`notebooks/colab_football.ipynb`](notebooks/colab_football.ipynb) dans Google Colab.

```bash
pip install -r requirements.txt
python scripts/telecharger_sportsmot.py v_G-vNjfx1GGc_c008   # extrait d'essai
python -m suivi_joueur lancer configs/football.yaml
```

Pour choisir un autre joueur, réglez `cible.image` dans la configuration, puis lancez :

```bash
python -m suivi_joueur apercu configs/football.yaml
```

L'aperçu numérote les joueurs et affiche le point à recopier dans `cible.point`. Les détections sont gardées sur disque, donc changer de joueur ne les recalcule pas.

## Fonctionnement

| Module | Fichier | Rôle |
| --- | --- | --- |
| Détection | `detection.py` | RF-DETR repère les personnes |
| Suivi | `suivi.py` | BoT-SORT relie les détections et compense le mouvement de la caméra |
| Cible | `cible.py` | Transforme le clic en piste, puis donne un état par image |
| Journal | `journal.py` | Écrit le CSV |
| Rendu | `rendu.py` | Recadre avec un mouvement lissé et assombrit le fond |
| Mesure | `evaluation.py` | Compare le suivi à des annotations |

États du journal :

- `SUIVI` : le joueur est vu.
- `MASQUE` : il disparaît brièvement puis sa piste reprend ; sa position est interpolée.
- `PERDU` : aucune position fiable. Les colonnes de position sont vides et toute l'image est assombrie.

## Premiers résultats

Mesures sur trois extraits de football de SportsMOT (18 à 22 secondes, 720p), avec RF-DETR Medium. On simule un clic sur chaque joueur visible à la première image, puis on compte les images où le suivi est sur le bon joueur (IoU d'au moins 0,5).

| Extrait | Joueurs | Méthode | Bien suivi | Avant sortie du champ | Transferts |
| --- | --- | --- | --- | --- | --- |
| `v_G-vNjfx1GGc_c008` | 12 | BoT-SORT | 76,0 % | 91,4 % | 0 |
| | | ByteTrack | 68,1 % | 83,4 % | 0 |
| `v_ITo3sCnpw_k_c010` | 12 | BoT-SORT | 42,9 % | 87,9 % | 2 |
| | | ByteTrack | 42,5 % | 86,4 % | 3 |
| `v_2QhNRucNC7E_c017` | 19 | BoT-SORT | 66,7 % | 88,8 % | 0 |
| | | ByteTrack | 67,2 % | 89,1 % | 2 |

« Avant sortie du champ » ne compte que les images précédant la première absence du joueur. « Transferts » compte les passages vers un autre joueur.

**Limite principale :** un joueur qui sort du champ de la caméra puis revient reçoit un nouveau numéro et n'est pas retrouvé. C'est la cause de la plupart des pertes, et l'objet de l'étape 2.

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

Les vidéos de match, les poids et les résultats ne sont pas dans le dépôt. [SportsMOT](https://github.com/MCG-NJU/SportsMOT) est réservé à un usage non commercial et ne peut pas être redistribué. RF-DETR (Nano à Large) et trackers sont sous licence Apache 2.0.
