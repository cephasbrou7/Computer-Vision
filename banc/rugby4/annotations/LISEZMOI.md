# Annotations de mesure

Faites à la main les 28 et 29 décembre 2026, avant de lancer le suivi, à partir des boîtes du détecteur actuel (le score est donc un peu optimiste, surtout pour la version actuelle). Format MOT : image (à partir de 1), joueur, x, y, largeur, hauteur, 1, 1, 1. Une ligne à zéro signifie « joueur inconnu sur cette image » : elle ne compte pas.

La règle est dans [rugby4.md](../../rugby4.md). Les dix premières vidéos de la liste convenaient toutes. Chaque passage dure 250 images. Dans deux vidéos, les joueurs attendent au début : le passage commence quand le jeu part.

| Fichier | Vidéo (Wikimedia Commons) | Première image | Joueurs |
|---|---|---|---|
| `perou.txt` | Costa Rica – Pérou 2021, vidéo 03 | 0 | 5 |
| `toads_uni.txt` | Toads – Uni, 3 mai 2014 (1) | 0 | 6 |
| `cal_noosa.txt` | Caloundra – Noosa, 28 juin 2014 | 60 | 3 |
| `mar_toads.txt` | Maroochydore – Toads, 10 mai 2014 | 60 | 7 |
| `uni_toads.txt` | Uni – Toads, 21 juin 2014 | 0 | 6 |
| `uni_cal.txt` | University – Caloundra, 19 juillet 2014 | 0 | 5 |
| `uru_usa.txt` | Uruguay – États-Unis 2016 (Try) | 0 | 6 |
| `uru_arg.txt` | Uruguay – Argentine XV 2018 (Kickoff) | 225 | 9 |
| `arg_can.txt` | Argentine – Canada 2017, vidéo 1 | 400 | 6 |
| `arg_chi.txt` | Argentine – Chili 2017 | 0 | 6 |

Les arbitres et les spectateurs ne sont pas annotés. Les joueurs trop cachés au départ, impossibles à suivre à l'œil ou connus sur moins de 50 images ne le sont pas non plus.

Le passage de `uru_usa.txt` est presque sans action : les joueurs se regroupent avant une reprise. Il est gardé, parce que les passages ont été choisis avant la mesure.
