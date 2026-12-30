# Rugby : couper les pistes aux contacts, règle écrite avant la mesure

Écrit le 29 décembre 2026, avant de recevoir les vidéos de la mesure et avant toute annotation.

**D'où vient l'idée.** Deux IA externes ont relu le projet. Copilot proposait de découper les pistes avant de les réunir, et toutes deux de s'abstenir quand le suivi n'est pas sûr. Leurs idées ont été essayées sur des pistes déjà calculées. La découpe de l'article GTA et les portraits multiples n'apportent rien ici. Couper à chaque contact semble utile.

**Ce que fait la version mesurée.**

1. Le suivi habituel est calculé comme aujourd'hui.
2. Chaque piste est coupée à l'image où elle touche le plus un autre joueur (`arbitre.coupe_contact: 0.4`), si chaque morceau garde au moins 5 images.
3. L'arbitre réunit les morceaux qui se ressemblent : ressemblance 0,7, sans écart exigé. Il compare toutes les vues dégagées de chaque morceau.
4. Le [détecteur entraîné sur le rugby](rugby3.md) sert de témoin (`relais.garder: controle`). Quand il montre un autre endroit (IoU sous 0,1) pendant 5 images de suite, le programme écrit `PERDU`. Il ne montre jamais le joueur à la place du suivi habituel.

**Ce que donnent les 22 extraits déjà utilisés** (150 joueurs, un clic sur la première image, juste / ailleurs) :

| | Actuel | Version mesurée |
|---|---|---|
| 12 extraits de réglage | 78,4 / 4,5 | 82,2 / 3,2 |
| 10 autres extraits | 75,2 / 3,4 | 79,6 / 4,6 |
| Les 22 | 76,9 / 4,0 | 81,0 / 3,8 |

Ces chiffres ne prouvent rien, pour trois raisons :

- environ 80 variantes ont été comparées sur ces mêmes extraits ;
- le gain vient surtout de deux extraits (`canada`, de 51 à 90 %, et `k725`, de 36 à 75 %, un seul joueur) ; `es2` recule de 96 à 85 % ;
- le choix des vues compte beaucoup. Avec les huit vues les plus dégagées, comme ailleurs dans le programme, le score tombe à 71,1 / 3,3. Avec des vues tirées au hasard, il va de 78,3 à 81,7. Toutes les vues sont donc gardées, pour ne pas dépendre d'un tirage.

## La mesure

- **Les vidéos.** Des vidéos libres de Wikimedia Commons, de passages jamais utilisés ici. On garde les dix premières de la liste ci-dessous qui conviennent. Une vidéo qui montre un match déjà utilisé, ou déjà retenu plus haut dans la liste, est écartée et signalée.
- **Le passage.** Le premier de la vidéo qui montre du jeu, sans changement de plan, avec au moins cinq joueurs reconnaissables sur sa première image. 250 images, ou moins si le plan est plus court, avec un minimum de 150. Il est choisi à l'œil, sans lancer le suivi.
- **Les annotations.** Publiées avant de lancer les suivis, avec les règles des mesures précédentes : un clic au centre de chaque joueur connu à la première image, sans numéro ni rappel ; un joueur connu sur moins de 50 images est retiré.
- **Une seule mesure**, avec le programme figé dans Git : version actuelle, puis version ci-dessus.
- **S'il y a moins de dix passages valables**, la mesure n'est pas lancée avant d'avoir complété la liste.

**La décision.** La nouvelle version est adoptée au rugby si, en moyenne sur les dix passages, les images justes montent d'au moins 2 points sans hausse des images ailleurs. Sinon, le programme actuel reste. Le résultat est publié dans les deux cas. Les 47 % du test final restent le score officiel du rugby.

**Liste, dans l'ordre.** Oyonnax – Bourg-en-Bresse 2018-2019 ; Maroochydore try at Uni ; Uni – Caloundra, 26 avril 2014 ; Uruguay – Chili 2016 (vidéo 1) ; puis Challenger de Montevideo 2024 : hommes samedi V1, V4, V5, V6, hommes dimanche V3, V5, V7, femmes samedi V1, V3 ; puis Punta del Este 2019 : n° 19, 22, 23, 24.

**Liste corrigée le 29 décembre 2026**, avant d'avoir reçu les vidéos demandées. Les trois premières de la liste, déjà en réserve, avaient seulement été regardées sur quelques images, sans lancer le suivi. Deux vidéos de la première version avaient déjà servi : Uruguay – Russie 2015 (test final) et Montevideo 2024, femmes dimanche V1 (banc). Elles sont retirées. Les quatre de Punta del Este 2019 les remplacent. Montevideo 2024 et Punta del Este 2019 ont déjà fourni des extraits de réglage : ces matchs seraient nouveaux, mais pas les tournois. Chaque vidéo sera comparée aux matchs déjà utilisés avant d'être retenue.

## Le résultat

Mesuré une seule fois, le 29 décembre 2026 : dix passages de 250 images, 56 joueurs. Les [annotations](rugby5/annotations/LISEZMOI.md) ont été publiées avant le calcul, dans le commit f1b2e0b. Les vingt calculs sont allés au bout du premier coup.

| Passage | Joueurs | Actuel : juste / ailleurs | Version mesurée : juste / ailleurs |
|---|---|---|---|
| Oyonnax – Bourg-en-Bresse | 5 | 99,0 / 0,0 | 97,3 / 0,0 |
| Uni – Caloundra | 5 | 79,2 / 10,4 | 77,1 / 2,9 |
| Uruguay – Chili 2016 | 7 | 94,5 / 1,5 | 93,6 / 1,5 |
| Montevideo, hommes samedi V1 | 6 | 90,6 / 5,4 | 80,1 / 0,6 |
| Montevideo, hommes samedi V4 | 6 | 75,5 / 8,7 | 88,7 / 0,0 |
| Montevideo, hommes dimanche V7 | 6 | 79,6 / 13,5 | 83,9 / 4,0 |
| Montevideo, femmes samedi V1 | 5 | 99,8 / 0,0 | 99,8 / 0,0 |
| Montevideo, femmes samedi V3 | 6 | 100,0 / 0,0 | 100,0 / 0,0 |
| Punta del Este n° 19 | 5 | 99,7 / 0,0 | 94,3 / 0,0 |
| Punta del Este n° 23 | 5 | 100,0 / 0,0 | 100,0 / 0,0 |
| **Moyenne des dix** | **56** | **91,8 / 3,9** | **91,5 / 0,9** |

Chiffres en %. « Ailleurs » : images où le programme montre un autre endroit que le joueur, sur les 250 images du passage.

**La nouvelle version n'est pas adoptée.** Les images justes baissent de 0,3 point, alors que la règle demandait 2 points de plus. Le programme garde son comportement. `arbitre.coupe_contact` et `relais.garder: controle` restent des options, éteintes par défaut.

**Ce que la mesure apprend.**

- Le gain de 4 points vu sur les 22 extraits déjà utilisés ne se retrouve pas sur des matchs neufs. Il venait surtout de deux extraits.
- Trois joueurs gagnent plus de 10 points, quatre en perdent plus de 10.
- Les images ailleurs passent de 3,9 à 0,9 %. Quand cette version ne sait plus, elle écrit plus souvent `PERDU` au lieu de montrer quelqu'un d'autre. La règle ne prévoyait pas d'adopter une version pour cette seule raison : elle n'est donc pas changée après coup.
- La mesure ne dit pas si cette baisse vient de la découpe ou du témoin, car les deux étaient allumés ensemble.

Ces passages sont courts et plus faciles que ceux du test final : 92 % n'est pas un progrès sur les 47 %, qui restent le score officiel du rugby.

## Ce qu'on en garde : une alarme

Le suivi ne change pas, mais les deux autres suivis servent de témoins. Avec `relais.alarme: true`, le programme liste les moments où l'un d'eux montre un autre endroit que le suivi habituel (IoU sous 0,1 pendant 5 images de suite) : le suivi du détecteur entraîné, et le suivi découpé aux contacts. Une personne regarde ces moments, puis corrige avec un second clic si besoin.

Sur les dix passages ci-dessus (56 joueurs) :

| | Détecteur entraîné seul | Les deux témoins |
|---|---|---|
| Joueurs confondus pendant au moins 5 images, signalés | 3 sur 7 | 6 sur 7 |
| Images où le programme montre un autre endroit, signalées | 212 sur 570 | 542 sur 570 |
| Alertes | 11 | 19 |
| dont justes / fausses / invérifiables | 4 / 2 / 5 | 8 / 3 / 8 |

Seules les images où la position du joueur est connue sont comptées. « Invérifiable » : la position du joueur n'est pas connue à ce moment.

**Ce n'est pas une nouvelle mesure.** L'alarme a été choisie après avoir vu ces passages, donc ces chiffres sont optimistes. Elle ne change aucun score du programme, et elle ne remplace pas de regarder la vidéo en entier : un joueur sur sept lui échappe ici.
