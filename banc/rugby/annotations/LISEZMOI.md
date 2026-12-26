# Annotations de mesure

Faites à la main le 26 décembre 2026, avant de lancer le suivi, à partir des boîtes du détecteur (le score est donc un peu optimiste). Format MOT : image (à partir de 1), joueur, x, y, largeur, hauteur, 1, 1, 1. Une ligne à zéro signifie « joueur inconnu sur cette image » : elle ne compte pas.

| Fichier | Match | Images de la vidéo d'origine | Joueurs |
|---|---|---|---|
| `chili.txt` | Uruguay-Chili 2023, vidéo 3 | 0 à 499 | 7 |
| `arxv.txt` | Uruguay-Argentine XV 2016 | 20 à 519 (la vidéo commence par un fondu au noir) | 14 |
| `fidji.txt` | Argentine-Fidji, Punta del Este 2017, vidéo 1 | 0 à 499 | 6 |
| `canada.txt` | Uruguay-Canada, Punta del Este 2017, vidéo 1 | 0 à 499 | 2 |

Les vidéos sont ramenées à 29,97 images par seconde ; `chili` est réduite à 1280 x 720. Les joueurs trop cachés au départ (mêlée, touche), impossibles à suivre à l'œil ou connus sur moins de 50 images ne sont pas annotés.
