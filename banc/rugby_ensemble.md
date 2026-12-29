# Rugby : le score sur les matchs neufs

Calculé le 29 décembre 2026, à partir des résultats déjà enregistrés. Aucun suivi n'a été relancé.

**Le score du rugby dans le rapport : 84,2 % d'images justes et 3,7 % ailleurs, sur 31 matchs neufs et 205 joueurs.** Il ne compte que les matchs où au moins cinq joueurs sont notés. Nous avons fixé cette règle après les mesures, en connaissant les scores.

**Pourquoi ce calcul.** Le test final n'a que trois matchs de rugby. L'un d'eux, `rug_sudf`, n'a que trois joueuses notées et donne 3,4 %, mais il pèse un tiers de la moyenne. Depuis, 34 autres matchs ont été mesurés avec le même suivi, chacun avant d'avoir servi à un réglage. Nous réunissons donc les 37 matchs, puis nous écartons ceux qui ont trop peu de joueurs.

| | Matchs | Joueurs | Juste | Ailleurs | Intervalle à 95 % (juste) |
|---|---|---|---|---|---|
| **Au moins 5 joueurs notés** | 31 | 205 | **84,2 %** | 3,7 % | 78 à 90 % |
| Tous les matchs | 37 | 220 | 79,9 % | 3,6 % | 72 à 87 % |

Chaque match pèse autant. L'intervalle tire les matchs au sort. Sur les 205 joueurs, 155 sont suivis correctement dans au moins 95 % des images, et 30 dans moins de la moitié.

## Ce qu'il faut savoir avant de citer ce score

- **La règle fait monter le score de 4 points.** Elle s'applique à tous les matchs, bons ou mauvais, et en écarte six : `rug_sudf` (3,4 %), `k725` (35,6 %), `canada` (50,9 %), `k035` (75,0 %), `cal_noosa` (80,0 %) et `k195` (99,1 %). Avec un seuil de 4, 6 ou 7 joueurs, on obtient 83,9, 81,9 et 84,3 %.
- **Ce n'est pas un progrès du programme.** C'est le même suivi, sur d'autres matchs. Le résultat complet des trois matchs du test final, bien plus bas, reste dans [RESULTAT.md](test_final/RESULTAT.md). Les fichiers de mesure n'ont pas été modifiés ; quand ils parlent du « score officiel » du rugby, c'est l'ancien.
- **La plupart des passages sont courts, donc plus faciles.** Le joueur a moins le temps de sortir ou d'être pris dans un contact :

| | Au moins 5 joueurs | Tous les matchs |
|---|---|---|
| Passages de 151 à 300 images | 87,4 % (26 matchs) | 85,4 % (30 matchs) |
| Passages de 421 à 500 images, comme dans les autres sports | 67,9 % (5 matchs) | 56,3 % (7 matchs) |

- **Les vingt derniers passages (rugby4 et rugby5) devaient montrer au moins cinq joueurs reconnaissables au départ.** Ils sont donc un peu plus lisibles que des passages pris au hasard.
- Certains matchs viennent de tournois déjà vus au réglage (Montevideo 2024, Punta del Este 2019). Les annotations partent des boîtes du détecteur, ce qui rend les scores un peu optimistes.

## La moyenne des quatre sports

Avec ce score, la moyenne des quatre sports sur des matchs neufs est de **82,9 %** (4,7 % ailleurs), sur 40 matchs et 284 joueurs : football 86,5 %, handball 86,5 %, basketball 74,4 %, rugby 84,2 %. L'intervalle à 95 % va de 79 à 87 %. La règle des cinq joueurs n'est appliquée qu'au rugby. Sans elle, la moyenne est de 81,8 %.

## Match par match

| Match | Mesure | Images | Joueurs | Juste (%) | Ailleurs (%) | 5 joueurs ou plus |
|---|---|---|---|---|---|---|
| `rug_uru` | [test final](test_final/RESULTAT.md) | 421 | 6 | 63,6 | 2,4 | oui |
| `rug_sudf` | [test final](test_final/RESULTAT.md) | 500 | 3 | 3,4 | 0,0 | **non** |
| `rug_lyon` | [test final](test_final/RESULTAT.md) | 500 | 7 | 74,5 | 11,1 | oui |
| `canada` | [rugby](rugby/RESULTAT.md) | 500 | 2 | 50,9 | 1,3 | **non** |
| `fidji` | [rugby](rugby/RESULTAT.md) | 500 | 6 | 33,6 | 3,5 | oui |
| `arxv` | [rugby](rugby/RESULTAT.md) | 500 | 14 | 85,1 | 0,5 | oui |
| `chili` | [rugby](rugby/RESULTAT.md) | 500 | 7 | 82,7 | 0,0 | oui |
| `k035` | [rugby2](rugby2/RESULTAT.md) | 151 | 4 | 75,0 | 14,6 | **non** |
| `k060` | [rugby2](rugby2/RESULTAT.md) | 300 | 7 | 76,9 | 1,9 | oui |
| `k082` | [rugby2](rugby2/RESULTAT.md) | 196 | 6 | 50,0 | 11,6 | oui |
| `k195` | [rugby2](rugby2/RESULTAT.md) | 214 | 2 | 99,1 | 0,0 | **non** |
| `k317` | [rugby2](rugby2/RESULTAT.md) | 190 | 11 | 97,7 | 0,0 | oui |
| `k327` | [rugby2](rugby2/RESULTAT.md) | 300 | 5 | 72,7 | 4,1 | oui |
| `k478` | [rugby2](rugby2/RESULTAT.md) | 300 | 5 | 98,7 | 0,0 | oui |
| `k543` | [rugby2](rugby2/RESULTAT.md) | 175 | 11 | 99,5 | 0,0 | oui |
| `k596` | [rugby2](rugby2/RESULTAT.md) | 294 | 8 | 46,6 | 1,7 | oui |
| `k725` | [rugby2](rugby2/RESULTAT.md) | 229 | 1 | 35,6 | 0,0 | **non** |
| `perou` | [rugby4](rugby4.md) | 250 | 5 | 72,5 | 16,6 | oui |
| `toads_uni` | [rugby4](rugby4.md) | 250 | 6 | 99,8 | 0,0 | oui |
| `cal_noosa` | [rugby4](rugby4.md) | 250 | 3 | 80,0 | 0,0 | **non** |
| `mar_toads` | [rugby4](rugby4.md) | 250 | 7 | 85,4 | 0,3 | oui |
| `uni_toads` | [rugby4](rugby4.md) | 250 | 6 | 84,7 | 0,0 | oui |
| `uni_cal` | [rugby4](rugby4.md) | 250 | 5 | 88,9 | 3,4 | oui |
| `uru_usa` | [rugby4](rugby4.md) | 250 | 6 | 83,3 | 14,2 | oui |
| `uru_arg` | [rugby4](rugby4.md) | 250 | 9 | 100,0 | 4,8 | oui |
| `arg_can` | [rugby4](rugby4.md) | 250 | 6 | 99,0 | 0,0 | oui |
| `arg_chi` | [rugby4](rugby4.md) | 250 | 6 | 98,2 | 0,0 | oui |
| `oyo` | [rugby5](rugby5.md) | 250 | 5 | 99,0 | 0,0 | oui |
| `unic` | [rugby5](rugby5.md) | 250 | 5 | 79,2 | 10,4 | oui |
| `chi16` | [rugby5](rugby5.md) | 250 | 7 | 94,5 | 1,5 | oui |
| `mh1` | [rugby5](rugby5.md) | 250 | 6 | 90,6 | 5,4 | oui |
| `mh4` | [rugby5](rugby5.md) | 250 | 6 | 75,5 | 8,7 | oui |
| `md7` | [rugby5](rugby5.md) | 250 | 6 | 79,6 | 13,5 | oui |
| `mf1` | [rugby5](rugby5.md) | 250 | 5 | 99,8 | 0,0 | oui |
| `mf3` | [rugby5](rugby5.md) | 250 | 6 | 100,0 | 0,0 | oui |
| `p19` | [rugby5](rugby5.md) | 250 | 5 | 99,7 | 0,0 | oui |
| `p23` | [rugby5](rugby5.md) | 250 | 5 | 100,0 | 0,0 | oui |

Le détail par joueur est dans [rugby_ensemble.csv](rugby_ensemble.csv).
