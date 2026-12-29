# Rugby : le relais entre deux suivis, règle écrite avant la mesure

Écrit le 28 décembre 2026, avant de recevoir les vidéos de la mesure.

**D'où vient l'idée.** Le [détecteur entraîné sur le rugby](rugby3.md) voit mieux les joueurs, mais le suivi du joueur cliqué ne gagne presque rien : 17 joueurs vont nettement mieux, 16 nettement moins bien. Les deux suivis ne perdent donc pas les mêmes joueurs.

**Le relais** (`suivi_joueur/relais.py`). On part du clic avec le détecteur entraîné. Quand ce suivi perd le joueur, le suivi habituel continue, à condition que les deux aient montré le même joueur sur au moins la moitié des 15 dernières images où ils donnaient tous deux une position. L'inverse est possible ensuite. Le calcul est environ deux fois plus long.

**Ce que donnent les 22 extraits déjà utilisés** (150 joueurs, un clic sur la première image) :

| | Actuel | Relais |
|---|---|---|
| 12 extraits de réglage | 78,4 % | 84,7 % |
| 10 autres extraits | 75,2 % | 78,6 % |
| Les 22 | 76,9 % | 81,9 % |

Ces extraits ont servi à trouver l'idée : ils ne prouvent rien. Quatre façons de combiner les deux suivis ont été comparées. Avec des durées de 1 à 60 images et des accords de 0,3 à 0,8, le résultat change peu.

## La mesure

- **Les vidéos.** Treize vidéos libres de Wikimedia Commons, de matchs jamais utilisés ici, choisies sur une vignette. On garde les dix premières de la liste ci-dessous qui conviennent.
- **Le passage.** Le premier de la vidéo qui montre du jeu, sans changement de plan, avec au moins cinq joueurs reconnaissables sur sa première image. Entre 150 et 300 images. Il est choisi à l'œil, sans lancer le suivi. Une vidéo sans passage valable est écartée et signalée.
- **Les annotations.** Faites avant de lancer les suivis, avec les règles des mesures précédentes : un clic au centre de chaque joueur connu à la première image, sans numéro ni rappel ; un joueur connu sur moins de 50 images est retiré.
- **Une seule mesure**, avec le programme figé dans Git : version actuelle, puis relais (`relais.poids`, `confiance_nouvelle` 0,6).

**La décision.** Le relais est adopté si, en moyenne sur les dix passages, les images justes montent d'au moins 2 points sans hausse des images ailleurs. Sinon, le programme actuel reste. Le résultat est publié dans les deux cas. Les 47 % du test final restent le score officiel du rugby.

**Liste, dans l'ordre.** Costa Rica – Pérou 2021 (vidéo 03) ; Toads – Uni, 3 mai 2014 (1) ; Caloundra – Noosa, 28 juin 2014 ; Maroochydore – Toads, 10 mai 2014 ; Uni – Toads, 21 juin 2014 ; University – Caloundra, 19 juillet 2014 ; Uruguay – États-Unis 2016 (Try) ; Uruguay – Argentine XV 2018 (Kickoff) ; Argentine – Canada 2017 (vidéo 1) ; Argentine – Chili 2017 ; Oyonnax – Bourg-en-Bresse 2018-2019 ; Maroochydore try at Uni ; Uni – Caloundra, 26 avril 2014.

## Le résultat

Mesuré une seule fois, le 29 décembre 2026 : dix passages de 250 images, 59 joueurs. Les [annotations](rugby4/annotations/LISEZMOI.md) ont été publiées avant le calcul. Trois calculs ont été coupés par manque de mémoire ou de temps, puis relancés à l'identique, avant d'avoir donné un résultat.

| Passage | Joueurs | Actuel : juste / ailleurs | Relais : juste / ailleurs |
|---|---|---|---|
| Costa Rica – Pérou | 5 | 72,5 / 16,6 | 83,1 / 12,7 |
| Toads – Uni | 6 | 99,8 / 0,0 | 99,8 / 0,0 |
| Caloundra – Noosa | 3 | 80,0 / 0,0 | 97,8 / 0,0 |
| Maroochydore – Toads | 7 | 85,4 / 0,3 | 87,9 / 5,0 |
| Uni – Toads | 6 | 84,7 / 0,0 | 74,5 / 4,5 |
| University – Caloundra | 5 | 88,9 / 3,4 | 99,4 / 0,0 |
| Uruguay – États-Unis | 6 | 83,3 / 14,2 | 100,0 / 9,7 |
| Uruguay – Argentine XV | 9 | 100,0 / 4,8 | 100,0 / 4,9 |
| Argentine – Canada | 6 | 99,0 / 0,0 | 83,1 / 11,7 |
| Argentine – Chili | 6 | 98,2 / 0,0 | 96,8 / 0,2 |
| **Moyenne des dix** | **59** | **89,2 / 3,9** | **92,2 / 4,9** |

Chiffres en %. « Ailleurs » : images où le programme montre un autre endroit que le joueur, sur les 250 images du passage.

**Le relais n'est pas adopté.** Les images justes montent de 3,0 points, plus que les 2 demandés. Mais les images ailleurs montent aussi, de 3,9 à 4,9 %, et la règle l'interdisait. Le programme garde son comportement ; `relais.poids` reste une option, vide par défaut.

Ces passages sont plus faciles que ceux du test final : 89 % n'est pas un progrès sur les 47 %, qui restent le score officiel du rugby.

**Ce que la mesure apprend.** Six joueurs gagnent plus de 10 points, quatre en perdent plus de 10. Trois de ces quatre échecs ont la même forme : dans la première seconde après le clic, le suivi du détecteur entraîné part sur un voisin collé au joueur, et le suivi habituel n'a plus la main. Si l'on pouvait garder pour chaque joueur la meilleure des deux vidéos, on aurait 97,3 % juste et 2,7 % ailleurs. C'est un plafond calculé après coup avec les réponses, pas un score du programme.

## Ce qu'on en fait

Le 29 décembre 2026, Cephas a choisi de créer les deux vidéos pour la vidéo officielle de rugby et de garder la meilleure à l'œil (`relais.garder: deux` dans `configs/rendu/rugby.yaml`). C'est une aide humaine, comme un second clic : aucun score automatique ne la compte.
