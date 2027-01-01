# Basketball : couper aux contacts, mais s'abstenir en cas de doute. Règle écrite avant la mesure

Écrit le 1er janvier 2027, avant de regarder une seule vidéo de la mesure.

**Le point de départ.** La [coupe aux contacts](basket_hand.md) fait monter les images justes de 73 à 84 % sur cinq matchs, mais elle montre plus souvent une autre personne (6,6 → 8,9 % d'images ailleurs). Elle n'a donc pas été adoptée.

**Ce qui change.** Après une coupe, l'arbitre réunissait deux morceaux même si un autre joueur ressemblait presque autant. Il exige maintenant une petite avance sur le deuxième candidat (`arbitre.ecart_morceaux: 0.015`). Sans cette avance, le morceau n'est pas montré : la vidéo indique que le joueur est perdu, au lieu d'en choisir un au hasard. Tout le reste est identique à la version coupe.

**Ce que donnent les extraits déjà utilisés** (18 extraits, 12 matchs, juste / ailleurs, en %, moyenne par extrait) :

| | Actuel | Coupe | Coupe prudente |
|---|---|---|---|
| 13 extraits de réglage | 73,2 / 6,9 | 83,2 / 7,6 | 81,6 / 4,5 |
| 5 extraits de la mesure précédente | 73,2 / 6,6 | 84,0 / 8,9 | 81,9 / 6,4 |
| **Les 18** | 73,2 / 6,8 | 83,4 / 8,0 | **81,7 / 5,0** |

Ces chiffres ne prouvent rien : ces extraits ont servi à choisir. Une centaine de variantes ont été comparées, dont une qui refaisait l'arbitre trente fois pour mesurer son doute, sans faire mieux. Toutes les avances entre 0,01 et 0,025 donnent 81 à 82 % d'images justes et 4,9 à 5,3 % ailleurs : la valeur retenue est au milieu.

## La mesure

- **Douze matchs de NBA (saison 2024-2025)**, tirés au sort parmi les 255 du jeu [F-16-NBA](https://huggingface.co/datasets/tsinghua-ee/F-16-NBA) (graine 20270101, [tirage](basket_nba/tirage.json)). Les matchs neufs de SportsMOT sont épuisés. Aucune vidéo de ce jeu n'a servi ici. Six autres matchs tirés au sort sont en réserve.
- **Un extrait par match.** Dans l'ordre du tirage, on prend le premier qui convient. Un extrait est écarté seulement s'il dure moins de 8 secondes avant un changement de plan, s'il ne montre pas le jeu vu par la caméra large dès la première image, ou si l'on ne peut pas suivre cinq joueurs à l'œil. Si les six premiers extraits d'un match sont écartés, le match est remplacé par le premier de la réserve. Chaque extrait écarté est signalé, avec la raison.
- **Préparation.** L'extrait s'arrête au premier changement de plan et il est ramené à 30 images par seconde, pour toutes les versions.
- **Les annotations.** Faites à la main par Claude, à partir des boîtes du détecteur, et publiées avant de lancer le moindre suivi. Les images où la position d'un joueur n'est pas sûre ne comptent pas. Un joueur connu sur moins de 50 images est retiré. Le score est donc un peu optimiste, pour toutes les versions.
- **Une seule mesure**, avec le programme figé dans Git : actuel, coupe, coupe prudente. Un clic au centre de chaque joueur connu à la première image, sans numéro ni rappel. Un calcul n'est relancé que s'il a planté.
- Les 12 matchs du test final ne servent pas, et le test final n'est pas refait.

**La décision.** La version prudente est adoptée pour le basketball si, en moyenne sur les matchs, les images justes montent d'au moins 2 points par rapport au programme actuel, sans hausse des images ailleurs. Sinon, le programme actuel reste. La version coupe est mesurée pour comparer, elle ne peut pas être adoptée. Le résultat est publié dans tous les cas. Le score officiel reste celui du test final. Football, handball et rugby ne changent pas.

## Le résultat

Mesuré une seule fois, le 1er janvier 2027 : douze matchs, 99 joueurs. Les [annotations](basket_nba/annotations/LISEZMOI.md) ont été publiées avant le calcul, dans le commit 35ffecb. Les calculs sont allés au bout du premier coup. Aucun match n'a été remplacé. Les extraits écartés sont dans le même dossier.

| Match | Joueurs | Actuel : juste / ailleurs | Coupe : juste / ailleurs | Coupe prudente : juste / ailleurs |
|---|---|---|---|---|
| `n_0002` | 8 | 67,0 / 11,3 | 74,9 / 11,3 | 72,4 / 11,3 |
| `n_0085` | 6 | 70,9 / 12,9 | 82,0 / 12,0 | 82,0 / 12,0 |
| `n_0146` | 10 | 94,4 / 0,0 | 94,9 / 1,9 | 94,9 / 1,9 |
| `n_0159` | 10 | 70,4 / 14,2 | 70,5 / 20,5 | 70,5 / 20,5 |
| `n_0189` | 6 | 72,2 / 8,5 | 83,3 / 8,0 | 83,3 / 8,0 |
| `n_0193` | 9 | 90,9 / 0,0 | 99,9 / 0,0 | 99,9 / 0,0 |
| `n_0215` | 7 | 83,2 / 0,0 | 92,2 / 0,5 | 92,2 / 0,4 |
| `n_0222` | 7 | 99,2 / 0,0 | 99,2 / 0,0 | 99,2 / 0,0 |
| `n_0227` | 9 | 84,5 / 5,7 | 84,5 / 5,7 | 84,5 / 5,7 |
| `n_0235` | 9 | 40,8 / 26,7 | 54,8 / 23,3 | 54,8 / 23,3 |
| `n_0236` | 8 | 78,5 / 3,1 | 86,9 / 1,5 | 86,9 / 0,0 |
| `n_0268` | 10 | 77,3 / 6,2 | 86,5 / 4,9 | 86,4 / 1,9 |
| **Moyenne** | **99** | **77,4 / 7,4** | **84,1 / 7,5** | **83,9 / 7,1** |

Chiffres en %. Pour refaire ce tableau : `python banc/basket_nba/mesurer.py bilan`.

**La règle est remplie : la version prudente est adoptée au basketball.** Les images justes montent de 6,5 points (intervalle à 95 % : +3,6 à +9,1) et aucun match ne recule. Dix-sept joueurs gagnent plus de 10 points, aucun n'en perd plus de 10.

**Ce que ce résultat ne dit pas.**

- Les images ailleurs baissent de 0,3 point, mais l'intervalle va de −1,7 à +1,3 : on peut dire qu'elles ne montent pas nettement, pas qu'elles baissent.
- L'abstention change peu de chose ici. La version coupe, sans elle, fait presque pareil (84,1 / 7,5). Sur les extraits de réglage, l'abstention retirait 3 points d'images ailleurs ; ici, 0,4. Le gain vient surtout de la coupe aux contacts.
- Deux matchs restent difficiles : `n_0159` passe de 14 à 20 % d'images ailleurs, et `n_0235` n'atteint que 55 % d'images justes.
- Ces extraits durent 9 à 13 secondes. Les chiffres ne se comparent pas directement à ceux du test final (74,4 %), mesurés sur d'autres matchs avec l'ancienne version.
