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
