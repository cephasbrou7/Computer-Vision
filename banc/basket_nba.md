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
