# Rapport : suivre et isoler un joueur dans quatre sports

> Version du 1er janvier 2027. Les résultats sur les vidéos officielles seront ajoutés à leur réception. Le détail de chaque essai est dans l'[annexe](essais.md).

## 1. Le problème

On désigne un joueur dans une vidéo de match. Le programme le suit, puis produit une vidéo centrée sur lui et un journal image par image. Le même programme sert au football, au basketball, au handball et au rugby.

Repérer les personnes est la partie facile : un détecteur public y arrive déjà bien. Le plus dur est de ne pas confondre le joueur avec un autre, quand deux joueurs se croisent ou quand il sort du champ et revient parmi des coéquipiers au même maillot. Nous avons donc mis l'effort sur l'identité.

Une règle guide nos choix : si le programme n'est pas sûr, il écrit `PERDU`. Pour un recruteur, trente secondes manquantes valent mieux que trente secondes d'un autre joueur.

![Dans chaque sport, le match à gauche et la vidéo isolée à droite](figures/isolation.jpg)

*Figure 1. À gauche, le match et le joueur désigné. À droite, la même image dans la vidéo produite.*

## 2. L'architecture

![Schéma de la solution](architecture.png)

**Détecter.** RF-DETR Medium repère les personnes sur chaque image, avec ses poids publics. Il retrouve 97,5 à 99,5 % des boîtes de joueurs sur huit extraits annotés de football et de basketball, donc nous ne l'avons pas réentraîné. Sa licence Apache 2.0 a aussi compté : les modèles YOLO d'Ultralytics sont sous AGPL.

**Suivre.** BoT-SORT relie les détections d'une image à l'autre et compense les mouvements de la caméra. Sur trois extraits de football, il fait mieux que ByteTrack : 61,9 % d'images correctes contre 57,5 %, et 2 passages sur un autre joueur contre 6. Tous les joueurs sont suivis, pas seulement la cible, ce qui permet d'écarter un coéquipier déjà identifié. Au football, le suivi compare aussi l'apparence des joueurs proches.

**Vérifier l'identité.** Quatre situations font perdre un joueur, et chacune a sa réponse :

| Situation | Réponse |
| --- | --- |
| Deux joueurs se touchent | SAM 2.1 suit leurs contours. Si un contour finit sur la piste de l'autre, l'échange est corrigé, à condition que la couleur du maillot ou le contour refait à l'envers le confirme. |
| Absence de moins d'une seconde | Une piste qui recommence au même endroit est raccordée. |
| Retour plus tardif | OSNet résume l'apparence de chaque piste, et un arbitre les compare toutes. Deux pistes visibles en même temps ne peuvent pas être le même joueur. Si un coéquipier ressemble presque autant à la cible, l'arbitre s'abstient. Au football et au handball, le trajet doit aussi être possible. |
| Coéquipiers qui se ressemblent | PARSeq, que nous avons entraîné sur des maillots, lit les numéros. Une lecture seule est souvent fausse, donc les lectures d'une même piste votent. |

Nous avons choisi les modèles de cette étape en les essayant :

- **SAM 2.1, dans sa plus petite version (`tiny`).** Deux boîtes qui se superposent ne se séparent pas, deux silhouettes si. Sur 7 extraits de basketball déjà utilisés (62 joueurs), la grande version n'apporte pas de gain : 72,2 % d'images justes contre 75,6 %, pour environ 2,3 fois plus de temps sans GPU. L'écart vient surtout d'un seul extrait. Détail en [annexe](essais.md#une-version-plus-grosse-de-sam).
- **OSNet.** Il a déjà appris à reconnaître des sportifs. Un modèle plus puissant, SOLIDER, que nous avons entraîné, obtient le même score sur 13 passages du banc (77,5 % contre 77,4 %), mais montre un autre endroit deux fois plus souvent (5,8 % des images contre 2,8 %). Détail dans le [README](../README.md#entraîner-un-meilleur-modèle-dapparence).
- **PARSeq.** Sans entraînement, il lit mal les maillots (39 % de bonnes réponses). Après le nôtre, il atteint 88 %. Nous ne l'avons pas comparé à un autre lecteur.

L'utilisateur peut donner le numéro du joueur, ou le désigner une seconde fois s'il est perdu. Ce second clic n'est utilisé dans aucun score de ce rapport.

**Produire.** Le cadre suit le joueur avec un mouvement lissé et le fond est assombri autour de sa silhouette. Le journal donne pour chaque image une position et un état : `SUIVI`, `DOUTE`, `MASQUE`, `PERDU` ou `REACQUIS`. Aucune position n'est inventée pendant une absence.

Avant tout cela, la vidéo est ramenée à 31 images par seconde au plus, car nos réglages viennent de vidéos de 24 à 30 images par seconde. Les changements de caméra sont repérés, et le suivi y repart de zéro : pour réunir deux pistes de plans différents, il faut le même numéro ou un second clic.

## 3. Comment nous avons mesuré

Nous avons réservé un [banc de mesure](../banc/LISEZMOI.md) de 23 passages et 300 joueurs, dans les quatre sports. Ses matchs ne servent jamais à régler ni à entraîner. On simule un clic sur chaque joueur visible à la première image, puis on compare le suivi aux positions annotées :

- **juste** : part des images où la boîte suivie recouvre la bonne (IoU d'au moins 0,5) ;
- **ailleurs** : part des images où le programme montre un endroit où le joueur n'est pas.

Un changement est réglé sur d'autres matchs, puis mesuré une seule fois sur le banc. Il est gardé s'il progresse.

Trois limites sont à connaître :

- **Dans 12 passages sur 23, la caméra est simulée.** Dix passages de football et deux de handball viennent de vidéos qui montrent tout le terrain. Nous y avons découpé une image qui suit le jeu, comme le ferait un caméraman.
- **Au rugby et sur trois passages de handball, 43 à 68 % des images ne comptent pas**, parce qu'on ne sait pas où est le joueur, souvent pris dans un regroupement. Leurs scores sont donc flatteurs : le rugby n'est pas notre meilleur sport.
- **Le rugby repose sur deux vidéos du même tournoi**, que nous avions déjà regardées.

## 4. Résultats

### Le suivi

![Score de chaque passage du banc, par sport](figures/scores.png)

*Figure 2. Images justes sur le banc. Chaque point est un passage.*

| Sport | Passages | Joueurs | Juste | Ailleurs |
| --- | --- | --- | --- | --- |
| Football | 13 | 213 | 82,8 % | 4,4 % |
| Handball | 5 | 53 | 79,6 % | 3,0 % |
| Basketball | 3 | 22 | 81,5 % | 2,8 % |
| Rugby | 2 | 12 | 83,7 % | 1,3 % |
| **Moyenne des sports** | **23** | **300** | **81,9 %** | **2,9 %** |

La moyenne cache un résultat très partagé. Sur 300 joueurs, 171 sont suivis correctement dans au moins 95 % des images, et 46 dans moins de la moitié. Quand le programme échoue, il perd le plus souvent le joueur ; il montre un autre endroit dans environ 3 % des images.

### Sur des matchs neufs : 40 matchs, 284 joueurs

Le banc a servi plusieurs fois à accepter ou à refuser un changement. Son score peut donc être trop favorable. Pour le vérifier, nous avons figé le programme, écrit [les règles](../banc/test_final/PROTOCOLE.md), puis mesuré une seule fois douze matchs nouveaux, trois par sport. Rien n'a été réglé ensuite. Au football, au handball et au basketball, le tableau donne ce résultat.

**Au rugby, le calcul est différent.** Trois matchs ne suffisaient pas : l'un n'avait que trois joueuses notées et pesait un tiers du score. Nous avons donc réuni ces trois matchs et les 34 autres matchs neufs mesurés ensuite avec le même suivi, puis gardé les 31 qui ont au moins cinq joueurs notés. **Nous avons fixé cette règle après les mesures, et elle fait monter le score** : avec les 37 matchs, il est de 79,9 %. Les six matchs écartés, dont un à 3 %, sont listés dans [banc/rugby_ensemble.md](../banc/rugby_ensemble.md). Le résultat complet des trois matchs de départ, bien plus bas, est dans [RESULTAT.md](../banc/test_final/RESULTAT.md).

| Sport | Matchs | Joueurs | Banc | Matchs neufs | Ailleurs |
| --- | --- | --- | --- | --- | --- |
| Football | 3 | 25 | 82,8 % | 86,5 % | 3,6 % |
| Handball | 3 | 35 | 79,6 % | 86,5 % | 7,4 % |
| Basketball | 3 | 19 | 81,5 % | 74,4 % | 4,0 % |
| Rugby, au moins 5 joueurs notés | 31 | 205 | 83,7 % | 84,2 % | 3,7 % |
| **Moyenne des sports** | **40** | **284** | **81,9 %** | **82,9 %** | **4,7 %** |

- **Le programme tient sur des matchs nouveaux au football, au handball et au basketball** : 82 % en moyenne sur ces trois sports, contre 81 % sur le banc.
- **Le score du rugby est flatteur.** 26 des 31 passages durent 5 à 10 secondes, ce qui est plus facile (87 %). Sur les cinq passages de 14 à 17 secondes, comparables à ceux des autres sports, le score est de 68 %.
- **Nos réglages par sport comptent peu** : 1,9 point en moyenne sur les douze matchs du test final, dû surtout à trois joueurs. C'est plutôt rassurant : le programme ne dépend pas d'ajustements fins.
- **L'architecture compte beaucoup** : 18 points de plus que le suivi seul sur ces mêmes douze matchs. Le gain est de 15 points au football, 18 au handball et 37 au basketball, mais seulement 4 au rugby.

L'intervalle à 95 % de la moyenne va de 79 à 87 %. Il reste optimiste, car trois sports n'ont que trois matchs chacun. Sans la règle des cinq joueurs, la moyenne serait de 81,8 %.

**Un second essai au rugby, sans gain.** Après le test final, nous avons rouvert les réglages du rugby seulement, avec huit extraits d'autres matchs. Deux corrections sur quatre y semblaient utiles. Mesurées une seule fois sur quatre matchs jamais vus (29 joueurs), elles n'apportent rien : 63,1 % avant comme après. Nous ne les avons donc pas gardées. Cette mesure précise le défaut : le programme suit bien les joueurs filmés de loin (83 et 85 %), mais perd ceux qui sortent de l'image juste après le clic (34 et 51 % sur les matchs filmés de près). Le détail est dans [banc/rugby](../banc/rugby/RESULTAT.md).

**Un troisième essai au rugby, gain trop faible.** Le contour vérifiait le clic, puis cherchait le joueur perdu dans les deux premières secondes. Sur dix matchs jamais vus (60 joueurs, passages de 5 à 10 secondes), le score passe de 75,2 à 76,5 %. Nous avions exigé 2 points avant de mesurer : la version n'est pas gardée. En revanche, **un second clic change tout**. Donné une seule fois, quand le joueur visible n'est plus suivi, il fait passer les quatorze matchs de ces deux essais de 72 à 92 % d'images justes. Environ un joueur sur quatre en a besoin. C'est une estimation, avec un clic parfaitement placé. Le détail est dans [banc/rugby2](../banc/rugby2/RESULTAT.md).

**Un quatrième essai au rugby, refusé avant la mesure finale.** Nous avons d'abord cherché où se perdent les joueurs, sur 22 extraits déjà utilisés (150 joueurs). Sur 23 points perdus, 14 le sont dès le clic ou dans les 2 premières secondes, 7 plus tard, et 1,5 parce que le joueur n'est pas détecté. Si le programme réunissait toujours les bonnes pistes, il passerait de 77 à 93 % : il voit les joueurs, mais les confond après un contact. Nous avons donc comparé l'aspect des deux joueurs avant et après chaque croisement, pour corriger les échanges. Sur 12 extraits de réglage, le score montait de 78,4 à 82,5 %. Sur les 10 autres, vérifiés une seule fois, il reste à 75,2 %, avec plus d'images ailleurs (3,4 puis 4,6 %). L'idée n'est pas gardée.

**Un cinquième essai au rugby : entraîner le détecteur.** Nous avons affiné RF-DETR sur 1 354 images de rugby annotées et 2 000 images de foule. Sur des vidéos mises de côté, il trouve 77 % des joueurs collés, contre 64 % avant. Le suivi du joueur cliqué gagne 4 points sur les 12 extraits de réglage (78,4 à 82,4 %), mais seulement 0,5 sur les 10 autres (75,2 à 75,7 %), alors que la règle écrite avant en demandait 2. Nous avons donc gardé le détecteur actuel. Mieux voir les joueurs ne suffit pas : il faut encore les reconnaître après un contact. Détail : `banc/rugby3.md`.

**Un sixième essai : le relais entre les deux suivis.** Les deux détecteurs ne perdent pas les mêmes joueurs. Nous avons donc laissé l'un continuer quand l'autre perd le joueur. Nous l'avons mesuré une seule fois, sur dix matchs jamais utilisés et 59 joueurs annotés à la main avant le calcul. Les images justes passent de 89,2 à 92,2 %, mais celles où le programme montre un autre endroit passent de 3,9 à 4,9 %. Notre règle, écrite avant, refusait toute hausse de ces erreurs : le relais n'est pas le comportement par défaut. Comme les deux suivis se trompent rarement sur les mêmes joueurs, la configuration de la vidéo officielle de rugby crée une vidéo avec chacun, et nous gardons la meilleure à l'œil. C'est une aide humaine : nos scores ne la comptent pas. Ces passages courts sont plus faciles que ceux du test final. Le détail est dans [banc/rugby4.md](../banc/rugby4.md).

**Un septième essai : couper les pistes aux contacts.** Deux IA externes ont relu le projet, et nous avons essayé leurs idées. La version retenue coupe chaque piste quand deux joueurs se touchent, réunit ensuite les morceaux qui se ressemblent, et écrit `PERDU` quand le suivi du détecteur entraîné montre un autre endroit. Sur les 22 extraits déjà utilisés, le score montait de 76,9 à 81,0 %. Mesurée une seule fois sur dix matchs neufs (56 joueurs annotés avant le calcul), elle passe de 91,8 à 91,5 % : elle n'est pas adoptée. En revanche, elle montre un autre endroit dans 0,9 % des images, contre 3,9 % avant. Elle se trompe moins, mais ne suit pas mieux. Le détail est dans [banc/rugby5.md](../banc/rugby5.md).

**Un huitième essai : la même idée au basketball et au handball.** Au basketball, 84 % des points perdus commencent quand deux joueurs se touchent. Nous avons donc repris la coupe aux contacts, avec un petit avantage pour les morceaux d'une même piste, et nous l'avons mesurée une seule fois sur cinq matchs neufs par sport (101 joueurs annotés avant le calcul). Au handball, elle ne change presque rien : 79,0 à 79,4 %. Au basketball, les images justes passent de 73,2 à 84,0 % et aucun joueur ne recule de plus de 10 points, mais celles où le programme montre un autre endroit passent de 6,6 à 8,9 %. Notre règle, écrite avant, refusait toute hausse de ces erreurs : le comportement par défaut ne change pas. Comme au rugby, la configuration de la vidéo officielle de basketball crée une vidéo avec chaque version, et nous garderons la meilleure à l'œil. Le détail est dans [banc/basket_hand.md](../banc/basket_hand.md).

### Ce qui a fait progresser le score

| Changement | Effet mesuré sur le banc |
| --- | --- |
| Lire les numéros, et vérifier la couleur des maillots | Moyenne de 74,3 à 77,4 % sur les 13 premiers passages |
| Arbitre moins prudent | Moyenne de 77,4 à 78,9 % sur ces 13 passages |
| Accepter des détections moins sûres au football | Football de 73,7 à 80,1 % sur 3 passages |
| Comparer l'apparence dès le suivi, au football | Football de 76,8 à 81,4 % sur 13 passages |
| Croire l'utilisateur quand il clique sur un joueur à moitié caché | Football de 81,4 à 82,8 % sur 13 passages |
| Vérifier avec le contour quel joueur est sous le clic | Handball de 78,5 à 79,6 % sur 5 passages (deux joueurs gagnés, un perdu) |

Plusieurs idées ont été refusées parce que le banc ou les extraits de réglage baissaient. Comparer l'apparence dès le suivi aide le football, mais fait baisser le handball et montre plus souvent un mauvais joueur au basketball et au rugby. L'[annexe](essais.md) raconte chaque essai.

### Avant le banc : les vidéos jamais vues

Un premier test, avec des réglages figés sur quatre extraits jamais regardés de football et de basketball, donnait 67 % d'images justes, contre 44 % pour le suivi seul. Nous visions 80 %. Un des quatre extraits était un échec (20 %) : la première image montre l'entre-deux, avec des joueurs serrés, et le suivi partait faux dès le début.

Dix essais au handball et au rugby ont aussi été contrôlés à l'œil : deux ont suivi un mauvais joueur, les autres sont corrects ou s'arrêtent sur `PERDU`.

### L'isolation

Bien suivre ne suffit pas : il faut aussi bien découper. Nous n'avons pas de vidéo de match avec des contours annotés. Nous avons donc comparé nos contours à ceux tracés à la main dans COCO, sur les photos qui montrent un ballon et au moins quatre personnes. Nous y avons gardé les personnes de la taille d'un joueur dans nos vidéos, soit 200 personnes sur 60 photos.

| Mesure | Résultat |
| --- | --- |
| Personnes détectées | 178 sur 200 |
| IoU entre notre contour et le contour annoté | 77 % en moyenne, 80 % en médiane |
| Contours ratés (IoU sous 50 %) | 3 % |
| Part de la personne qui est bien éclairée | 91 % |
| Part de la zone éclairée qui est bien la personne | 85 % |

Les moins bons contours sont des personnes à moitié cachées par d'autres, dont des spectateurs. Les contours de COCO sont eux-mêmes approximatifs, ce qui limite le score possible. Cette mesure porte sur des photos : elle ne dit rien de la stabilité du contour pendant un mouvement. Le modèle SAM juste au-dessus (`small`) gagne 1,7 point d'IoU. Nous gardons `tiny`, car il sert aussi à vérifier les contacts et ses réglages ont été validés sur le banc.

Le cadre fait trois fois la hauteur du joueur. Sur nos quatre exemples, le joueur reste entièrement dans le cadre à toutes les images où il est suivi.

Commande : `python scripts/mesurer_isolation.py --nombre 400`.

## 5. Analyse par sport

**Football.** Le suivi est stable quand les joueurs sont espacés. Il se dégrade quand ils sont serrés : le passage le plus faible (56 %) est un coup de pied arrêté. Il se dégrade aussi quand ils sont petits. Le détecteur trouve 95 % des joueurs de 35 à 45 pixels de haut, mais 60 % en dessous.

**Basketball.** Les joueurs se chevauchent beaucoup : 41 % des boîtes sur un extrait, contre 2 % sur un extrait de football. Le contour y est le plus utile, avec 18 points gagnés sur un extrait, mais 1 seul sur un autre.

**Handball.** La caméra pivote à chaque contre-attaque et les joueurs sortent souvent du champ. Le numéro aide nettement, car il est grand et visible devant comme derrière : deux joueurs perdus à leur sortie sont retrouvés et suivis jusqu'à la fin.

**Rugby.** Le score de 84 % vient surtout de passages courts. Sur les passages longs, il tombe à 68 % : c'est alors notre sport le plus faible. Dans une mêlée, plusieurs joueurs partagent une seule boîte, et le programme perd la cible.

![Le n° 12 du rugby avant, pendant et après le contact où il est perdu](figures/perte_rugby.jpg)

*Figure 3. Un échec. Le n° 12 passe derrière des adversaires, puis un coéquipier, le n° 88, lui passe devant. Le programme le déclare `PERDU` plutôt que de suivre le mauvais joueur. Un second clic le redonne.*

## 6. Coût de calcul

| Extrait | Matériel | Temps |
| --- | --- | --- |
| Football, 480 images | GPU T4 (Colab gratuit) | 3 min 27 s, hors chargement |
| Basketball, 500 images | GPU T4 (Colab gratuit) | 4 min 55 s, chargement compris |
| Football, 500 images | 4 cœurs, sans GPU | environ 9 min |
| Les quatre sports, 64 secondes de match | 4 cœurs, sans GPU, dans Docker | 36 min |

Il faut donc compter 3 à 5 minutes avec un GPU pour 20 secondes de match. Chaque temps vient d'une seule mesure, et la vitesse de Colab change d'une session à l'autre. L'étape la plus longue est la production de la vidéo (84 secondes sur les 3 min 27 s), car le contour est calculé à chaque image. Le détail est en [annexe](essais.md#temps-de-calcul-étape-par-étape).

## 7. Ce que nous avons essayé puis abandonné

- Couper une piste dès que son apparence change : le score du basketball tombait de 58 % à 36 % avec un seuil strict.
- Confirmer une correction avec le seul contour à rebours : le résultat était faux sur le rugby. La couleur du maillot est venue compléter ce contrôle.
- Deviner la position d'un joueur sorti du champ moins de deux secondes : un cercle vide restait affiché. Sur nos extraits annotés, ces positions au bord de l'image étaient justes dans moins d'une image sur dix. Les retirer change les scores de 0,2 point au plus.
- Lire les numéros des joueurs de 45 à 65 pixels : de loin, les rayures d'un maillot étaient lues comme un « 11 » et deux joueurs différents étaient réunis. Un extrait de football perdait 6 points.
- Lire les maillots avec PARSeq sans l'affiner : 36 séquences lues sur 363 et 39 % de bonnes réponses, contre 221 lues et 88 % après entraînement.
- Au football, pour les joueurs serrés : couper une piste quand son apparence change, contrôler les échanges entre deux joueurs après un contact, ajouter la couleur du maillot au suivi ou à l'arbitre. Aucune de ces idées ne faisait mieux que les deux corrections gardées sur les matchs de réglage.
- Au rugby, couper une piste dont le maillot change et couper plus tôt quand deux numéros sont lus : un point gagné au réglage, aucun sur quatre matchs nouveaux.
- Au rugby, vérifier le clic avec le contour et s'en servir pour retrouver le joueur perdu dans les deux premières secondes : 3,5 points gagnés au réglage, 1,4 sur dix matchs nouveaux.
- Au basketball, remplacer SAM 2.1 `tiny` par la version `large`, ou lui donner une mémoire qui distingue les sosies (DAM4SAM) : aucun gain sur 7 extraits déjà utilisés.
- Couper au maillot sans regarder les voisins : le score du basketball tombait à 63,1 %.

## 8. Limites et suite

Au rugby, le programme n'est pas fiable sans aide : il faut redonner environ un joueur sur quatre par un second clic. Avec cette aide, il suit le bon joueur dans 92 % des images, selon notre estimation.

Le moment du premier clic compte aussi. Sur 22 extraits de rugby déjà utilisés (150 joueurs), un seul clic sur la première image donne 77 % d'images justes. Le même clic, placé au milieu du plus long passage où le joueur est seul, donne 88 %, et moins d'images sur un autre joueur (1,9 % au lieu de 4,0 %). Trois extraits baissent. La commande `apercu` propose donc une photo de chaque joueur à ce moment-là. C'est une estimation, faite sur des matchs déjà vus et en supposant que l'utilisateur reconnaît son joueur : elle ne remplace pas le score sur les matchs neufs.

La faiblesse principale reste l'identité. La lecture des numéros l'améliore, mais elle ne peut rien quand le joueur est de face au football, trop loin ou de profil. Pour les joueurs de moins de 35 pixels, on pourrait détecter par morceaux d'image. Le calcul serait plus long pour un gain limité, car ces cas sont rares dans nos extraits.

La page web ne propose au clic que les joueurs détectés avec une confiance d'au moins 0,4. Pour désigner un joueur à moitié caché, il faut donc choisir une autre image, ou écrire son point dans la configuration.

En attendant, un rappel suffit dans les deux cas essayés. Le n° 18 du handball passe de 136 à 391 images suivies sur 432. La joueuse n° 16 du rugby est suivie jusqu'à l'image 530 sur 580.
