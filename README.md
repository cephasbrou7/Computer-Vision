# Détection, suivi et isolation d'un joueur

À partir d'une vidéo de match et d'un clic sur un joueur, le programme suit ce joueur et produit :

- `joueur_isole.mp4` : une vidéo recadrée sur lui, avec le reste de l'image assombri ;
- `journal.csv` : son état et sa position à chaque image.

**État du projet : étape 2 sur 4, en cours.** La chaîne complète fonctionne sur le football et retrouve un joueur qui sort du champ puis revient. Le suivi du contour, les trois autres sports et Docker viennent ensuite.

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

L'aperçu numérote les joueurs et affiche le point à recopier dans `cible.point`. Les détections et les empreintes d'apparence sont gardées sur disque, donc changer de joueur ne les recalcule pas.

## Fonctionnement

| Module | Fichier | Rôle |
| --- | --- | --- |
| Détection | `detection.py` | RF-DETR repère les personnes |
| Suivi | `suivi.py` | BoT-SORT relie les détections et compense le mouvement de la caméra |
| Apparence | `apparence.py` | OSNet résume l'aspect de chaque piste à partir de quelques vues dégagées |
| Arbitre | `arbitre.py` | Réunit les pistes d'un même joueur |
| Cible | `cible.py` | Transforme le clic en piste, puis donne un état par image |
| Journal | `journal.py` | Écrit le CSV |
| Rendu | `rendu.py` | Recadre avec un mouvement lissé et assombrit le fond |
| Mesure | `evaluation.py` | Compare le suivi à des annotations |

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

| Extrait | Joueurs | Bien suivi sans arbitre | Bien suivi avec arbitre | Transferts sans / avec |
| --- | --- | --- | --- | --- |
| `v_G-vNjfx1GGc_c008` | 12 | 76,0 % | 91,3 % | 0 / 1 |
| `v_ITo3sCnpw_k_c010` | 12 | 42,9 % | 72,6 % | 2 / 3 |
| `v_2QhNRucNC7E_c017` | 19 | 66,7 % | 86,8 % | 0 / 2 |
| `v_i2_L4qquVg0_c009` (contrôle) | 17 | 53,6 % | 77,5 % | 2 / 25 |
| `v_dw7LOz17Omg_c053` (contrôle) | 20 | 36,3 % | 52,8 % | 9 / 20 |

« Transferts » compte les passages du suivi vers un autre joueur. Les seuils de l'arbitre ont été comparés sur les trois premiers extraits seulement. Les deux extraits de contrôle ont ensuite servi à corriger la règle du clic, mais pas les seuils. OSNet a été entraîné sur la partie « train » de SportsMOT ; ces extraits viennent de la partie « val ».

**Limites constatées :**

- **Joueurs très petits.** Dans `v_dw7LOz17Omg_c053`, ils mesurent 32 à 50 pixels de haut et plusieurs ne sont pas détectés à l'image du clic.
- **Clic sur un joueur caché.** S'il n'est pas détecté, le clic peut désigner le joueur devant lui. C'est la cause de 20 des 25 transferts de `v_i2_L4qquVg0_c009`. Il vaut mieux choisir une image où le joueur est dégagé.
- **Échange pendant un contact.** Si le suivi change de joueur au milieu d'une piste, l'arbitre ne le voit pas. Le suivi du contour doit traiter ce cas.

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

Les vidéos de match, les poids et les résultats ne sont pas dans le dépôt. [SportsMOT](https://github.com/MCG-NJU/SportsMOT) est réservé à un usage non commercial et ne peut pas être redistribué. RF-DETR (Nano à Large), trackers et reid sont sous licence Apache 2.0.
