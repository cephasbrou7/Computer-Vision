# Annexe : le détail des essais

Ce document complète le [rapport](rapport.md). Il garde tous les tableaux et l'histoire de chaque réglage, y compris ceux qui ont échoué. Les chiffres sont ceux du jour de chaque essai : les scores actuels sont dans le rapport.

## Ce qu'apporte chaque brique

| Extrait | Sport | Suivi seul | + arbitre et raccord | + contour | + coupure au maillot |
| --- | --- | --- | --- | --- | --- |
| `v_G-vNjfx1GGc_c008` | football | 76,0 % (0) | 91,3 % (1) | 91,3 % (1) | 91,3 % (1) |
| `v_2QhNRucNC7E_c017` | football | 66,7 % (0) | 86,8 % (2) | 86,8 % (2) | 86,8 % (2) |
| `v_ITo3sCnpw_k_c010` | football | 42,9 % (2) | 72,7 % (4) | 75,8 % (1) | 75,8 % (1) |
| `v_i2_L4qquVg0_c009`, contrôle | football | 53,6 % (2) | 77,5 % (24) | 77,5 % (24) | 77,6 % (19) |
| `v_dw7LOz17Omg_c053`, contrôle | football | 36,3 % (9) | 52,9 % (20) | 53,9 % (15) | 53,9 % (15) |
| `v_BgwzTUxJaeU_c008` | basketball | 31,0 % (8) | 62,1 % (12) | 80,4 % (3) | 80,9 % (2) |
| `v_5ekaksddqrc_c001`, contrôle | basketball | 31,9 % (8) | 46,5 % (14) | 47,5 % (11) | 47,5 % (11) |

Le nombre de transferts est entre parenthèses.

L'arbitre apporte le plus gros gain, mais il ajoute aussi des transferts : il réunit parfois deux joueurs différents. Le contour ne sert presque à rien dans les extraits de football où les joueurs se touchent peu. Au basketball, le gain dépend de la vidéo : 18 points sur le premier extrait, 1 point sur l'extrait de contrôle.

Une version précédente atteignait 60,3 % sur `v_dw7LOz17Omg_c053`. Elle vérifiait les contacts de tous les joueurs. La version actuelle ne vérifie que ceux de la cible. C'est probablement la cause de cette baisse, mais nous ne l'avons pas isolée.

## Vidéos jamais vues, réglages figés

### Football et basketball

| Extrait | Sport | Suivi seul | + arbitre et raccord | + contour | + coupure au maillot |
| --- | --- | --- | --- | --- | --- |
| `v_i2_L4qquVg0_c006` | football | 58,4 % (3) | 70,6 % (8) | 74,6 % (7) | 74,6 % (6) |
| `v_dw7LOz17Omg_c067` | football | 77,7 % (2) | 89,4 % (3) | 98,1 % (1) | 98,1 % (1) |
| `v_4r8QL_wglzQ_c001` | basketball | 26,3 % (3) | 46,9 % (17) | 73,4 % (3) | 73,4 % (3) |
| `v_00HRwkvvjtQ_c001` | basketball | 14,5 % (25) | 27,7 % (28) | 26,1 % (53) | 20,3 % (52) |
| Moyenne | | 44 % | 59 % | 68 % | 67 % |

La coupure au maillot a été ajoutée après le premier passage. Elle n'a pas été réglée sur ces extraits.

Nous visions 80 % en moyenne et nous ne les atteignons pas. Un seul extrait sur quatre dépasse ce score. Au basketball, le résultat change beaucoup d'une vidéo à l'autre.

Sur `v_4r8QL_wglzQ_c001`, le programme suit un mauvais joueur dans moins de 2 % des images ; presque toutes les pertes sont des `PERDU`. Deux joueurs sortis du champ n'ont jamais été reconnus à leur retour.

`v_00HRwkvvjtQ_c001` est un échec. Le programme y suit un mauvais joueur dans environ 30 % des images, et il ne sait pas qu'il se trompe. La première image est l'entre-deux, avec des joueurs serrés au centre : pour trois joueurs sur huit, le suivi est faux dès les trois premières images. Choisir une image où le joueur est dégagé devrait aider, mais nous ne l'avons pas mesuré. La coupure au maillot y retire aussi des images correctes : un joueur bien suivi sur 654 images n'en garde que 122, contre 311 images fausses ramenées à 9.

### Avec la lecture des numéros

Les tableaux précédents sont mesurés sans les numéros. Cette étape a été ajoutée ensuite et réglée sur les onze extraits déjà cités, qui ne prouvent donc plus rien pour elle. Nous l'avons mesurée sur cinq autres extraits, jamais utilisés, sans plus toucher aux réglages.

« Juste » est la part d'images où le bon joueur est suivi. « Faux » est la part d'images où un autre joueur annoté est suivi à sa place. Dans la dernière colonne, on donne aussi le numéro du joueur, relevé à l'œil avant la mesure quand il est lisible.

| Extrait | Sport | Sans numéros, juste (faux) | Numéros lus | Numéros lus et numéro donné |
| --- | --- | --- | --- | --- |
| `v_i2_L4qquVg0_c010` | football | 39,0 % (12,7 %) | 53,2 % (12,7 %) | 77,9 % (0,0 %) |
| `v_ITo3sCnpw_k_c011` | football | 46,7 % (0,9 %) | 71,5 % (1,4 %) | 78,4 % (1,4 %) |
| `v_BgwzTUxJaeU_c012` | basketball | 36,9 % (6,7 %) | 44,5 % (16,4 %) | 60,6 % (4,0 %) |
| `v_00HRwkvvjtQ_c005` | basketball | 70,0 % (9,7 %) | 71,8 % (2,4 %) | 78,8 % (2,5 %) |
| `v_5ekaksddqrc_c003` | basketball | 69,7 % (2,5 %) | 75,8 % (8,1 %) | 81,2 % (1,4 %) |
| Moyenne | | 52 % (6,5 %) | 63 % (8,2 %) | 75 % (1,9 %) |

Les cinq scores montent. Mais lire les numéros sans connaître celui du joueur a un défaut : sur deux extraits de basketball, le programme suit plus souvent quelqu'un d'autre. Quand une piste mélange deux joueurs, il la rattache au numéro qu'il y a lu, qui n'est pas forcément celui du joueur cliqué. Donner le numéro corrige ce cas. C'est donc l'usage que nous conseillons, à condition que le numéro soit exact.

Nous n'atteignons toujours pas 80 % en moyenne.

Ces cinq extraits viennent des mêmes matchs que des extraits de réglage. Les maillots et la caméra sont donc déjà connus, même si les images sont nouvelles.

Trois passages de matchs entièrement nouveaux ont ensuite été mesurés, dans le jeu de données TeamTrack, avec le numéro du joueur donné. Un seul joueur est suivi par passage. **Le gain ne s'y retrouve pas.**

| Passage | Images justes sans numéros | Avec numéros | Effet |
| --- | --- | --- | --- |
| Handball, n° 14 | 334 sur 479 | 334 sur 479 | Aucun |
| Basketball, n° 12 | 319 sur 479 | 319 sur 479 | Aucun |
| Football, n° 4 | 197 sur 387 | 197 sur 387 | Un autre joueur suivi pendant 42 images, corrigé depuis |

Au football, le programme laissait le joueur `PERDU` après son retour. Avec les numéros, il a repris quelqu'un d'autre à la fin, sur la seule apparence : un joueur ressemblant avait été écarté grâce à son numéro, et l'arbitre avait cessé de douter. Nous avons corrigé cette règle. Un joueur écarté par son numéro compte encore comme sosie, et l'erreur disparaît, sans changer aucun score de nos seize extraits annotés. Le joueur reste cependant `PERDU` après son retour. Un second clic règle ce cas mieux que la lecture : 307 images justes. Trois joueurs ne suffisent pas pour conclure, mais ils montrent que la moyenne du tableau précédent ne se transpose pas à tous les matchs.

Sur les onze extraits de réglage, la moyenne passe de 71 % à 77 % sans donner de numéro, et aucun ne recule.

### Handball et rugby, contrôle à l'œil

| Vidéo | Joueur | Résultat |
| --- | --- | --- |
| Handball `v329c147` | n° 84 | Correct jusqu'à sa sortie du champ. Il ne revient pas. |
| Handball `v329c147` | n° 18 rouge | Correct jusqu'à sa sortie du champ. Il ne revient pas. |
| Handball `c618a8bf` | n° 32 | Correct jusqu'à sa sortie, image 119 sur 432, puis `PERDU`. Avec les numéros : retrouvé et suivi jusqu'à la fin. |
| Handball `c618a8bf` | n° 18 | Correct jusqu'à sa sortie, image 136. Il revient vers l'image 190 et n'est pas reconnu. Avec les numéros : retrouvé et suivi jusqu'à la fin. |
| Handball `3513fa06` | n° 10 | Correct jusqu'à l'image 310 sur 442, puis l'étiquette passe sur un adversaire. |
| Handball `3513fa06` | joueur blanc | Correct jusqu'à sa sortie, image 74, puis `PERDU`. |
| Rugby V1 | n° 9 | Correct jusqu'au regroupement, image 88 sur 580, puis `PERDU`. Avec les numéros : 261 images suivies. |
| Rugby V1 | n° 16 | Correct jusqu'à l'image 320 environ sur 580, puis l'étiquette passe sur l'arbitre du match. |
| Rugby V2 | n° 3 | Sort du champ dès l'image 18, puis `PERDU`. |
| Rugby V2 | n° 4 | Correct jusqu'à l'image 170 sur 1 161, puis `PERDU`. |

Sur dix essais, deux ont suivi un mauvais joueur. Les autres sont corrects ou s'arrêtent sur `PERDU`, parfois très tôt.

L'erreur du n° 10 a conduit à la coupure au maillot, qui la corrige : il est alors suivi jusqu'à la fin. Nous avons ensuite essayé la même règle sur la joueuse n° 16, qui n'avait pas servi à la construire. Elle n'a rien changé. L'image est voilée et les couleurs avant et après le contact restent trop proches. Quatre autres descriptions de la couleur ont été comparées sans mieux séparer les joueurs. La coupure au maillot aide donc dans certains cas, pas dans tous.

## Le banc de mesure : vingt-trois passages, quatre sports

Les tests précédents étaient trop petits pour décider si une nouvelle version vaut mieux que l'ancienne, et ils ne donnaient aucun score au handball ni au rugby. Nous avons donc réservé treize passages, tirés au sort, dans des matchs qui ne servent ni aux réglages ni à l'entraînement. Neuf viennent de matchs jamais utilisés : trois au football, trois au basketball et trois au handball. Les annotations de huit passages ont été faites pour ce projet. Dix passages de football ont été ajoutés ensuite, tirés au sort de la même façon (voir plus bas).

| Passage | Sport | Joueurs | Sans numéros, juste (ailleurs) | Version actuelle, numéros lus |
| --- | --- | --- | --- | --- |
| `foot_128057` | football | 18 | 81,5 % (0,0 %) | 98,9 % (0,0 %) |
| `foot_132831` | football | 21 | 42,8 % (7,7 %) | 65,2 % (8,9 %) |
| `foot_117093` | football | 17 | 90,3 % (0,0 %) | 96,1 % (0,0 %) |
| `foot_117092` | football | 19 | non mesuré | 81,6 % (6,3 %) |
| `foot_118575` | football | 18 | non mesuré | 84,1 % (5,6 %) |
| `foot_118576` | football | 17 | non mesuré | 88,0 % (4,0 %) |
| `foot_118577` | football | 17 | non mesuré | 70,4 % (7,6 %) |
| `foot_118578` | football | 14 | non mesuré | 98,3 % (0,6 %) |
| `foot_128058` | football | 18 | non mesuré | 56,4 % (16,3 %) |
| `foot_132877` | football | 15 | non mesuré | 90,6 % (7,0 %) |
| `foot_sn051` * | football | 5 | non mesuré | 71,4 % (0,6 %) |
| `foot_sn095` * | football | 19 | non mesuré | 89,2 % (0,0 %) |
| `foot_sn190` * | football | 15 | non mesuré | 85,7 % (0,0 %) |
| `hand_400ab028` | handball | 9 | 78,3 % (0,0 %) | 89,0 % (0,0 %) |
| `hand_5b140508` | handball | 6 | 98,9 % (3,1 %) | 98,9 % (0,0 %) |
| `hand_v337355822` | handball | 9 | 66,4 % (1,2 %) | 75,6 % (1,2 %) |
| `hand_tt_660-690` * | handball | 15 | 72,2 % (0,5 %) | 65,5 % (7,2 %) |
| `hand_tt_570-600` * | handball | 14 | 56,9 % (16,8 %) | 68,9 % (6,7 %) |
| `v_bQNDRprvpus_c008` | basketball | 9 | 77,6 % (0,8 %) | 88,2 % (0,8 %) |
| `v_BdD9xu0E2H4_c013` | basketball | 10 | 54,7 % (9,7 %) | 75,6 % (7,7 %) |
| `v_aVfJwdQxCsU_c001` | basketball | 3 | 80,6 % (0,0 %) | 80,6 % (0,0 %) |
| `rugby_f1` * | rugby | 7 | 62,2 % (2,6 %) | 69,1 % (2,6 %) |
| `rugby_f2` * | rugby | 5 | 98,3 % (0,0 %) | 98,3 % (0,0 %) |
| **Football, 3 premiers passages** | | 56 | 71,6 % (2,6 %) | 86,7 % (3,0 %) |
| **Football, 13 passages** | | 213 | non mesuré | 82,8 % (4,4 %) |
| **Handball** | | 53 | 74,5 % (4,3 %) | 79,6 % (3,0 %) |
| **Basketball** | | 22 | 70,9 % (3,5 %) | 81,5 % (2,8 %) |
| **Rugby** | | 12 | 80,2 % (1,3 %) | 83,7 % (1,3 %) |
| **Moyenne des sports, 13 premiers passages** | | 143 | 74,3 % (2,9 %) | 82,9 % (2,5 %) |
| **Moyenne des sports, 23 passages** | | 300 | non mesuré | **81,9 % (2,9 %)** |

\* Match ou vidéo déjà essayé auparavant, sans servir aux réglages.

La colonne « Sans numéros » a été mesurée avec les anciens réglages (`ecart` à 0,03, suivi plus strict au football). Avec eux et la lecture des numéros, la moyenne était de 77,4 % (2,8 %).

« Juste » est la part d'images où le bon joueur est suivi. « Ailleurs » est la part d'images où le programme montre un endroit où il n'est pas.

**Ce que ces chiffres disent, et ce qu'ils ne disent pas.**

- Au rugby et sur les trois premiers passages de handball, on ne sait pas où est le joueur dans 43 à 68 % des images, souvent dans un regroupement ou hors du champ. Ces images ne comptent pas. Les scores du rugby et du handball sont donc plus flatteurs que ceux du football et du basketball : le rugby n'est pas notre meilleur sport. Le banc compare deux versions du programme, pas deux sports.
- Le rugby repose sur deux vidéos du même tournoi, déjà regardées. Il manque un match vraiment nouveau.
- La plupart des erreurs sont des pertes. Le programme montre un autre endroit dans environ 3 % des images, et 4,4 % au football.

Un test final sur douze matchs jamais ouverts complète ce banc : [protocole](../banc/test_final/PROTOCOLE.md) et [résultat](../banc/test_final/RESULTAT.md).

## Ce que le banc nous a appris, réglage par réglage

- **Croire l'utilisateur quand il clique.** Nous avons cherché pourquoi les joueurs serrés sont perdus, sur 24 extraits de six matchs. Une part importante vient du clic : le joueur désigné est à moitié caché, le détecteur en doute, et le programme partait sur son voisin. Nous avons essayé huit idées et gardé deux corrections : le clic suffit à commencer le suivi, et une apparence trop différente (cosinus sous 0,68) interdit une association. Les matchs de réglage passent de 81,6 % à 84,5 %. Douze séquences de ces mêmes matchs, jamais ouvertes avant, passent de 82,0 % à 83,7 %, et les images ailleurs de 5,6 % à 4,5 %. Sur le banc, mesuré une fois, **le football passe de 81,4 % à 82,8 %** (intervalle à 95 % du gain : de +0,4 à +2,5 points), et les images ailleurs de 6,0 % à 4,4 %. Le gain vient de cinq joueurs sur 213 : pour quatre d'entre eux, le programme montrait quelqu'un d'autre pendant presque tout l'extrait. Aucun joueur ne recule de plus de 0,4 point. L'interdiction d'associer aidait au réglage mais ne change presque rien ici. Le problème des joueurs serrés en cours de jeu n'est donc pas réglé.

- **Vérifier le clic avec le contour, au handball seulement.** Quand un voisin cache à moitié le joueur cliqué, la boîte la plus proche du clic n'est pas toujours la sienne. SAM 2.1 trace donc le contour de la personne sous le clic, la suit pendant une seconde, et le programme choisit la piste qui correspond à ce contour. Sur le banc, mesuré une fois, **le handball passe de 78,5 % à 79,6 %** et les images ailleurs de 3,7 % à 3,0 %. Seuls trois joueurs sur 53 changent : deux sont retrouvés presque en entier, un autre est complètement perdu alors qu'il était bien suivi. Le gain est donc fragile. Au football, la même vérification fait passer le score de 82,8 % à 82,3 % et les images ailleurs de 4,4 % à 5,0 % : elle est refusée. La mesure y a été arrêtée quand les trois derniers joueurs ne pouvaient plus changer la décision. Au rugby, elle ne change rien. Au basketball, elle n'aidait pas dès le réglage.
- **Croire le clic au handball ne marche pas.** Le réglage `clic_confirme`, gardé au football, fait baisser le handball de 78,5 % à 76,5 %. Il y est refusé.

- **Regarder l'apparence dès le suivi aide nettement au football.** L'apparence ne servait qu'à la fin, pour recoller les pistes. BoT-SORT peut aussi s'en servir à chaque image. Une première version, réglée sur quatre matchs, a échoué sur deux matchs de contrôle : pendant un croisement, l'empreinte mélangeait deux joueurs, et le suivi partait sur le mauvais. Nous ignorons donc les empreintes prises quand deux boîtes se recouvrent de plus de moitié (IoU de 0,5). Avec cette règle, les six matchs de réglage passent de 81,7 % à 85,9 %. Sur douze séquences de ces mêmes matchs, jamais ouvertes avant, le score passe de 69,3 % à 77,3 % et les images ailleurs de 8,3 % à 6,4 %. Sur les treize passages du banc, mesurés une fois, **le football passe de 76,8 % à 81,4 %** (intervalle à 95 % du gain : de +2,3 à +7,2 points), et les images ailleurs de 6,5 % à 6,0 %. Trente joueurs sur 213 gagnent plus de 10 points, six en perdent autant. Les neuf petits joueurs de `foot_132831` passent de 26 % à 41 %, mais ce passage montre plus souvent un autre endroit (13,6 % contre 8,4 %).
- **La même idée est refusée dans les trois autres sports.** Au basketball, elle montrait bien plus souvent un autre joueur dès les extraits de réglage. Au handball, elle semblait bonne au réglage, mais le banc baisse de 78,5 % à 77,3 %, avec 5,9 % d'images ailleurs contre 3,7 %. Au rugby, `rugby_f1` gagne 2 points mais montre plus souvent un autre endroit (5,9 % contre 2,6 %) : cela suffisait à dépasser la limite fixée d'avance, et la mesure de la seconde vidéo a été arrêtée.
- **La taille du joueur compte beaucoup au football.** Sur `foot_132831`, les neuf joueurs de moins de 45 pixels de haut à la première image n'étaient suivis que dans 17 % des images. Le détecteur n'est pas en cause : il voit ces petits joueurs dans 72 à 99 % des images, mais avec une confiance faible, et le suivi les abandonnait. Agrandir l'image par morceaux avant la détection n'apporte presque rien (97 à 99 % de joueurs vus contre 98 % sur des extraits de réglage réduits à 60 %, pour 2,5 à 7 fois plus de calcul). Au football, le suivi accepte donc maintenant des détections moins sûres (`confiance_forte` 0,3 et `confiance_nouvelle` 0,4 au lieu de 0,5). Réglé sur ces extraits réduits et sur six extraits d'origine, puis mesuré une fois, ce choix fait passer le football de 73,7 % à 80,1 %. Les neuf petits joueurs montent à 26 %. En contrepartie, les images ailleurs passent de 2,6 % à 3,6 %, surtout pour deux joueurs de `foot_132831` déjà mal suivis. Le même assouplissement au handball (0,35) a été mesuré et refusé : 75,8 % contre 76,7 %.
- **L'endroit du retour aide, mais moins que prévu.** Les petits joueurs sont suivis par morceaux que l'arbitre ne recolle pas. Sur quatre extraits de réglage réduits à 60 %, on obtient 69 % d'images justes, et 85 % si les morceaux étaient parfaitement recollés. L'arbitre peut donc aussi tenir compte du trajet : le mouvement de la caméra est retiré, un trajet impossible est refusé, et la piste qui reprend là où l'autre s'arrête est avantagée. Sur les extraits de réglage, le football gagnait 5 points et le handball 2. Sur le banc, mesuré une fois, le handball passe de 76,7 % à 78,5 % et les images ailleurs de 4,3 % à 3,7 % ; le gain de points vient d'un seul joueur sur 53. Le football ne passe que de 80,1 % à 80,9 %, avec 4,2 % d'images ailleurs contre 3,6 % : quatre joueurs montent nettement, trois baissent. C'est moins que le point fixé d'avance pour garder un changement, donc ce réglage a été refusé au football. Au rugby et au basketball, il n'aidait pas dès le réglage.
- **Régler sur plus de matchs change la conclusion au football.** Les essais précédents venaient de trois matchs seulement. Nous avons donc préparé 18 extraits de neuf autres matchs filmés de loin (SoccerNet-GSR, sans match commun avec le banc à ce moment-là) : six matchs pour régler, trois mis de côté pour contrôler. Le réglage retenu fait participer toutes les détections à la première association (`confiance_forte` 0,2) et donne au trajet un poids plus faible (`trajet` 0,05). Il fait passer les matchs de réglage de 79,4 % à 81,7 %, et les trois matchs de contrôle de 81,4 % à 83,9 %, avec moins d'images ailleurs dans les deux cas. Sur le banc, mesuré une fois, le football passe de 80,1 % à 81,9 % et les images ailleurs de 3,6 % à 3,1 %. Le gain vient surtout de trois joueurs de `foot_128057` ; un joueur recule nettement sur chacun des deux autres passages. Les neuf petits joueurs de `foot_132831` restent à 26 %. Comme le trajet avait déjà été mesuré une première fois au football sur ce banc avec un autre réglage, les matchs de contrôle sont la preuve la plus solide.
- **Trois passages de football ne suffisaient pas.** Un seul joueur pouvait déplacer le score du football de presque deux points. Nous avons donc ajouté dix passages jamais regardés, en fixant la règle de décision avant de mesurer. Le football y est plus dur : 75,2 % d'images justes, contre 81,9 % sur les trois premiers passages. Sur ces dix passages, le réglage actuel obtient 75,2 % contre 74,4 % pour l'ancien, avec autant d'images ailleurs (7,5 %). L'écart est trop petit pour être sûr (intervalle à 95 % : de −0,9 à +2,8 points) : il est gardé parce qu'il ne fait pas moins bien. Sur l'ensemble des treize passages, le football était alors à 76,8 %.
- **Une idée refusée : donner une seconde chance aux joueurs vus faiblement.** Beaucoup de petits joueurs sont détectés dès le début, mais trop faiblement pour que le suivi commence. Nous avons suivi aussi ceux qui sont vus faiblement pendant au moins 0,8 seconde. Le score montait de 0,9 point sur les matchs de réglage et de contrôle, baissait de 1,6 point sur les trois premiers passages du banc, et ne montait que de 0,6 point sur les dix nouveaux, sous le point fixé d'avance.
- **L'arbitre était trop prudent.** Pour redonner son identité à un joueur qui revient, il exigeait 0,03 d'avance sur le deuxième candidat. Nous avons comparé 30 réglages sur 12 extraits de réglage, dont trois de handball et un de rugby annotés pour cela, puis figé 0,02 avant de mesurer le banc une seule fois. La moyenne passe de 77,4 % à 78,9 %. Cinq joueurs sur 143 sont retrouvés plus longtemps, aucun ne recule, et le programme ne montre pas plus souvent un autre endroit. Sur les extraits de réglage, en revanche, les images ailleurs montaient de 10,6 % à 11,1 % : le risque n'est pas nul.
- **Un même numéro peut exister dans les deux équipes.** La première version de la lecture des numéros faisait perdre 22 points à `v_bQNDRprvpus_c008` : elle réunissait le 13 américain avec le 13 brésilien, et le 10 avec le 10. Le modèle d'apparence les trouvait assez semblables (0,69 et 0,79, pour un seuil de 0,65). Le programme compare maintenant aussi la couleur des maillots. Le seuil a été choisi sur des extraits de réglage, puis figé. Ce passage remonte à 78,4 %, les douze autres ne changent pas, et la moyenne des sports passe de 75,4 % à 77,4 %. Le défaut a été trouvé sur ce passage : le gain de 23 points y est donc attendu, et ne se retrouvera que dans les matchs où deux adversaires portent le même numéro.
- **Lire les numéros aide dans quatre passages sur treize**, et ne fait plus baisser aucun score. Le plus gros gain est de 21 points, sur `v_BdD9xu0E2H4_c013`.
- **`hand_tt_570-600` était le passage de handball où le programme se trompait le plus de joueur** (17 % d'images ailleurs, 7 % depuis que le contour vérifie le clic).

## Une version plus grosse de SAM

Le basketball perd surtout des joueurs quand ils se touchent. Nous avons donc essayé, le 31 décembre 2026, deux variantes de SAM 2.1 à la place de la version `tiny`, sans rien changer d'autre :

- `large`, la plus grosse version publiée ;
- DAM4SAM, qui garde les poids de `tiny` mais retient aussi les sosies du joueur. Nous avons réécrit cette mémoire d'après l'étude, sans reprendre le code des auteurs.

L'essai porte sur un extrait par match, soit 7 extraits de basketball et 62 joueurs. Ces extraits avaient déjà servi. Entre parenthèses, la part d'images où le programme montre un autre endroit :

| Extrait | Joueurs | `tiny` | DAM4SAM | `large` |
| --- | --- | --- | --- | --- |
| `v_00HRwkvvjtQ_c003` | 10 | 96,6 % (0,0 %) | 96,6 % (0,0 %) | 96,7 % (0,0 %) |
| `v_4r8QL_wglzQ_c001` | 10 | 96,9 % (0,0 %) | 96,9 % (0,0 %) | 96,9 % (0,0 %) |
| `v_5ekaksddqrc_c001` | 10 | 52,3 % (5,2 %) | 52,3 % (5,2 %) | 54,8 % (5,1 %) |
| `v_BdD9xu0E2H4_c013` | 10 | 75,6 % (7,7 %) | 75,6 % (7,7 %) | 72,7 % (6,6 %) |
| `v_BgwzTUxJaeU_c012` | 10 | 39,0 % (11,8 %) | 38,9 % (7,0 %) | 40,1 % (11,4 %) |
| `v_aVfJwdQxCsU_c001` | 3 | 80,6 % (0,0 %) | 80,6 % (0,0 %) | 80,6 % (0,0 %) |
| `v_bQNDRprvpus_c008` | 9 | 88,2 % (0,8 %) | 74,1 % (4,4 %) | 63,7 % (4,1 %) |
| **Moyenne** | **62** | **75,6 % (3,6 %)** | **73,6 % (3,5 %)** | **72,2 % (3,9 %)** |

Aucune variante n'apporte de gain, donc `tiny` reste. Nous ne concluons pas que les deux autres sont moins bonnes : sans le dernier extrait, les trois versions se valent (73,5 %, 73,5 % et 73,6 %). Sur 4 cœurs sans GPU, `large` demande environ 2,3 fois plus de temps que `tiny`. Nous n'avons essayé ni les autres sports, ni des matchs neufs.

## Temps de calcul, étape par étape

Temps mesurés sur 4 cœurs de processeur, sans GPU ni autre calcul en cours, pour un seul joueur. Ils datent d'avant le 25 décembre :

| Étape | Football, 480 images en 1280 × 720 | Rugby, 570 images en 960 × 720 |
| --- | --- | --- |
| Détecter | 159 s | 178 s |
| Suivre | 4 s | 7 s |
| Arbitre | 13 s | 19 s |
| Contacts (contour et maillots) | 20 s | 290 s |
| Produire la vidéo | 147 s | 179 s |
| **Total, chargement compris** | **5 min 46 s** | **11 min 16 s** |

L'écart vient des contacts : onze épisodes ont été vérifiés dans l'extrait de rugby. La lecture des numéros, ajoutée ensuite, prend 32 secondes de plus sur un extrait de football de 480 images et 44 secondes sur un extrait de basketball de 500 images. Pour un autre joueur de la même vidéo, les détections et les empreintes déjà calculées sont réutilisées.

Avec un GPU T4 dans Google Colab gratuit, lecture des numéros comprise :

| Étape | Football, 480 images, 25 décembre | Football, même extrait, 23 décembre | Basketball, 500 images, 23 décembre |
| --- | --- | --- | --- |
| Détecter | 47 s | 33 s | 36 s |
| Suivre | 34 s | 13 s | 21 s |
| Arbitre | 18 s | 11 s | 20 s |
| Contacts (contour et maillots) | 11 s | 12 s | 80 s |
| Numéros | 12 s | 10 s | 23 s |
| Produire la vidéo | 84 s | 97 s | 109 s |
| **Total** | **3 min 27 s**, hors chargement | **3 min 01 s**, chargement compris | **4 min 55 s**, chargement compris |

Il faut donc compter 3 à 5 minutes pour 20 secondes de match. Chaque temps vient d'une seule mesure, et la vitesse de Colab change d'une session à l'autre : la détection, que nous n'avons pas modifiée, a pris 14 secondes de plus le 25 décembre.

Entre ces deux dates, deux choses ont changé :

- Au football, le suivi compare aussi l'apparence des joueurs. L'étape « Suivre » passe de 13 à 34 secondes avec le GPU, et de quelques secondes à 150 secondes sur 4 cœurs sans GPU. Sans GPU, un extrait de football de 500 images prend maintenant environ 9 minutes, lecture des numéros comprise.
- L'image suivante se prépare pendant que la précédente se dessine. Le résultat est identique. Produire la vidéo prend 84 secondes au lieu de 97, alors que presque toutes les autres étapes étaient plus lentes ce jour-là.

Le 25 décembre, nous avons répété le rendu final : quatre vidéos, une par sport, traitées à la suite dans Docker avec `docker compose up`, sans GPU. Le tout a pris 36 minutes pour 64 secondes de match, dont quelques minutes pendant qu'un autre essai occupait aussi la machine. Les étapes les plus longues sont les contacts au rugby (469 secondes) et au basketball (257 secondes). En regardant les vidéos produites, le joueur désigné est le bon dans les quatre. Au football, il est déclaré hors de vue quand la caméra le quitte, à la 15e seconde. Ces extraits avaient déjà servi à nos réglages ou à nos contrôles : la répétition vérifie la commande et la durée, pas le score.
