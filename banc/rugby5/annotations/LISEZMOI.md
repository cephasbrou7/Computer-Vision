# Annotations de mesure

Faites à la main le 29 décembre 2026, avant de lancer le moindre suivi, à partir des boîtes du détecteur actuel (le score est donc un peu optimiste, surtout pour la version actuelle). Format MOT : image (à partir de 1), joueur, x, y, largeur, hauteur, 1, 1, 1. Une ligne à zéro signifie « joueur inconnu sur cette image » : elle ne compte pas.

La règle est dans [rugby5.md](../../rugby5.md). Chaque passage dure 250 images.

| Fichier | Vidéo (Wikimedia Commons) | Première image | Joueurs |
|---|---|---|---|
| `oyo.txt` | Oyonnax – Bourg-en-Bresse 2018-2019 | 0 | 5 |
| `unic.txt` | Uni – Caloundra, 26 avril 2014 | 0 | 5 |
| `chi16.txt` | Uruguay – Chili 2016, vidéo 1 | 440 | 7 |
| `mh1.txt` | Montevideo 2024, hommes samedi V1 | 0 | 6 |
| `mh4.txt` | Montevideo 2024, hommes samedi V4 | 0 | 6 |
| `md7.txt` | Montevideo 2024, hommes dimanche V7 | 0 | 6 |
| `mf1.txt` | Montevideo 2024, femmes samedi V1 | 180 | 5 |
| `mf3.txt` | Montevideo 2024, femmes samedi V3 | 240 | 6 |
| `p19.txt` | Punta del Este 2019, n° 19 | 180 | 5 |
| `p23.txt` | Punta del Este 2019, n° 23 | 80 | 5 |

**Vidéos écartées, dans l'ordre de la liste :**

- Maroochydore try at Uni : image entrelacée et mêlées. On ne peut pas suivre cinq joueurs à l'œil pendant 50 images. Elle avait d'abord été retenue, puis écartée en l'annotant.
- Montevideo, hommes samedi V5 et V6 : probablement le même match que V4.
- Montevideo, hommes dimanche V3 et V5 : mêmes équipes que dimanche V1, déjà utilisé pour les réglages.
- Punta del Este n° 22 : même match que le n° 21, déjà utilisé.

Pour Uruguay – Chili, le passage prévu commençait à l'image 360. Quatre joueurs seulement y étaient reconnaissables dès le départ : il commence donc à l'image 440. Dans ce passage, un officiel cache presque tout après 110 images, et les joueurs ne sont plus notés ensuite.

Les arbitres et les spectateurs ne sont pas annotés. Les joueurs trop cachés au départ, impossibles à suivre à l'œil ou connus sur moins de 50 images ne le sont pas non plus.
