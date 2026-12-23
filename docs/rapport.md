# Rapport : suivre et isoler un joueur dans quatre sports

> Brouillon du 23 décembre 2026. Il manque le temps de calcul sur GPU et les résultats sur les vidéos officielles.

## 1. Le problème

On désigne un joueur dans une vidéo de match. Le programme doit le suivre, puis produire une vidéo centrée sur lui et un journal image par image. Le même programme doit servir au football, au basketball, au handball et au rugby.

Un détecteur déjà entraîné repère déjà bien les personnes, sauf les très petites. Les erreurs les plus gênantes arrivent quand deux joueurs se croisent, ou quand le joueur sort du champ et revient parmi des coéquipiers qui portent le même maillot. Nous avons donc mis l'effort sur l'identité du joueur.

Une règle guide les choix qui suivent : si le programme n'est pas sûr, il écrit `PERDU`. Pour un recruteur, trente secondes manquantes valent mieux que trente secondes d'un autre joueur.

## 2. L'architecture

![Schéma de la solution](architecture.png)

### Détecter

RF-DETR Medium repère les personnes sur chaque image. Nous utilisons ses poids publics, sans réentraînement. Sa licence Apache 2.0 a compté dans le choix, car les modèles YOLO d'Ultralytics sont sous AGPL.

### Suivre

BoT-SORT relie les détections d'une image à l'autre et compense les mouvements de la caméra. Nous l'avons comparé à ByteTrack sur trois extraits de football : 61,9 % d'images correctes contre 57,5 %, et 2 transferts d'identité contre 6. Tous les joueurs sont suivis, pas seulement la cible. C'est ce qui permet ensuite d'écarter un coéquipier déjà identifié.

### Vérifier l'identité

Trois situations font perdre un joueur. Chacune a sa réponse.

**Un contact.** SAM 2.1 suit la silhouette des joueurs pendant qu'ils se touchent. Si une silhouette finit sur la piste d'un autre, les numéros ont été échangés et on les corrige. SAM peut se tromper aussi, donc une correction demande un second avis : la couleur du maillot, ou le contour refait à l'envers. Après le contact, si la piste porte le maillot du voisin, elle est coupée.

**Une absence de moins d'une seconde.** Si une piste s'arrête et qu'une autre commence au même endroit, elles sont réunies.

**Un retour plus tardif.** OSNet résume l'apparence de chaque piste, puis un arbitre compare toutes les pistes entre elles. Deux pistes visibles en même temps ne peuvent pas être le même joueur. Si un coéquipier ressemble presque autant à la cible, l'arbitre s'abstient.

L'utilisateur peut alors désigner le joueur une seconde fois. Ce rappel est facultatif et n'est utilisé dans aucun score de ce rapport.

### Produire

Le cadre suit le joueur avec un mouvement lissé, et le fond est assombri autour de sa silhouette. Le journal donne pour chaque image une position et un état : `SUIVI`, `DOUTE`, `MASQUE`, `PERDU` ou `REACQUIS`.

## 3. Comment nous avons mesuré

Pour le football et le basketball, nous utilisons les annotations de SportsMOT. On simule un clic sur chaque joueur visible à la première image. Une image est correcte si la boîte suivie recouvre la bonne boîte avec un IoU d'au moins 0,5. Un transfert est un passage du suivi sur un autre joueur.

Il n'existe pas d'annotations pour nos vidéos de handball et de rugby. Elles ont été contrôlées à l'œil, sur des images réparties dans la vidéo. Ces résultats sont moins solides et sont présentés à part.

Les seuils de l'arbitre ont été choisis sur trois extraits de football. D'autres extraits servent de contrôle. Une troisième série, jamais regardée avant, a été lancée avec des réglages figés pour savoir si le programme généralise.

## 4. Résultats

### Le détecteur

Sur huit extraits annotés de football et de basketball, RF-DETR retrouve entre 97,5 % et 99,5 % des boîtes de joueurs. C'est pourquoi nous ne l'avons pas réentraîné : les images perdues viennent de l'identité. Il n'y a pas de mesure équivalente pour le handball et le rugby.

### Ce qu'apporte chaque brique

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

### Vidéos jamais vues, réglages figés

#### Football et basketball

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

#### Handball et rugby, contrôle à l'œil

| Vidéo | Joueur | Résultat |
| --- | --- | --- |
| Handball `v329c147` | n° 84 | Correct jusqu'à sa sortie du champ. Il ne revient pas. |
| Handball `v329c147` | n° 18 rouge | Correct jusqu'à sa sortie du champ. Il ne revient pas. |
| Handball `c618a8bf` | n° 32 | Correct jusqu'à sa sortie, image 119 sur 432, puis `PERDU`. |
| Handball `c618a8bf` | n° 18 | Correct jusqu'à sa sortie, image 136. Il revient vers l'image 190 et n'est pas reconnu. |
| Handball `3513fa06` | n° 10 | Correct jusqu'à l'image 310 sur 442, puis l'étiquette passe sur un adversaire. |
| Handball `3513fa06` | joueur blanc | Correct jusqu'à sa sortie, image 74, puis `PERDU`. |
| Rugby V1 | n° 9 | Correct jusqu'au regroupement, image 88 sur 580, puis `PERDU`. |
| Rugby V1 | n° 16 | Correct jusqu'à l'image 320 environ sur 580, puis l'étiquette passe sur l'arbitre du match. |
| Rugby V2 | n° 3 | Sort du champ dès l'image 18, puis `PERDU`. |
| Rugby V2 | n° 4 | Correct jusqu'à l'image 170 sur 1 161, puis `PERDU`. |

Sur dix essais, deux ont suivi un mauvais joueur. Les autres sont corrects ou s'arrêtent sur `PERDU`, parfois très tôt.

L'erreur du n° 10 a conduit à la coupure au maillot, qui la corrige : il est alors suivi jusqu'à la fin. Nous avons ensuite essayé la même règle sur la joueuse n° 16, qui n'avait pas servi à la construire. Elle n'a rien changé. L'image est voilée et les couleurs avant et après le contact restent trop proches. Quatre autres descriptions de la couleur ont été comparées sans mieux séparer les joueurs. La coupure au maillot aide donc dans certains cas, pas dans tous.

## 5. Analyse par sport

**Football.** Les joueurs sont espacés, le suivi est donc le plus stable. Le problème est leur taille : dans `v_dw7LOz17Omg_c053`, ils font 32 à 50 pixels de haut à la première image, et certains ne sont pas détectés au moment du clic. Sur nos sept extraits de football, le détecteur trouve 95 % des joueurs de 35 à 45 pixels, mais seulement 60 % en dessous de 35 pixels. Ces derniers ne représentent que 0,4 % des boîtes.

**Basketball.** Sur `v_BgwzTUxJaeU_c008`, 41 % des boîtes chevauchent nettement celle d'un autre joueur, contre 2 % sur un extrait de football. Le détecteur hésite davantage, et nous avons abaissé le seuil de confiance du suivi de 0,5 à 0,3.

**Handball.** La caméra pivote à chaque contre-attaque et les joueurs sortent souvent du champ. Dans nos essais, l'arbitre n'a pas reconnu le n° 18 à son retour.

**Rugby.** Dans un regroupement ou une mêlée, plusieurs joueurs partagent une seule boîte. Le programme n'a plus rien pour distinguer la cible, et la perd.

## 6. Coût de calcul

Temps mesurés sur 4 cœurs de processeur, sans GPU ni autre calcul en cours, pour un seul joueur :

| Étape | Football, 480 images en 1280 × 720 | Rugby, 570 images en 960 × 720 |
| --- | --- | --- |
| Détecter | 159 s | 178 s |
| Suivre | 4 s | 7 s |
| Arbitre | 13 s | 19 s |
| Contacts (contour et maillots) | 20 s | 290 s |
| Produire la vidéo | 147 s | 179 s |
| **Total, chargement compris** | **5 min 46 s** | **11 min 16 s** |

L'écart vient des contacts : onze épisodes ont été vérifiés dans l'extrait de rugby. Pour un autre joueur de la même vidéo, les détections et les empreintes déjà calculées sont réutilisées.

Le temps sur un GPU T4 reste à mesurer avec cette version.

## 7. Ce que nous avons essayé puis abandonné

- Couper une piste dès que son apparence change : le score du basketball tombait de 58 % à 36 % avec un seuil strict.
- Confirmer une correction avec le seul contour à rebours : le résultat était faux sur le rugby. La couleur du maillot est venue compléter ce contrôle.
- Couper au maillot sans regarder les voisins : le score du basketball tombait à 63,1 %.

## 8. Limites et suite

La faiblesse principale est la reconnaissance d'un joueur qui revient après une sortie du champ. Lire le numéro du maillot serait la piste la plus directe, quand il est lisible. Pour les joueurs de moins de 35 pixels, on pourrait détecter par morceaux d'image. Le calcul serait plus long pour un gain limité, car ces cas sont rares dans nos extraits.

En attendant, un rappel suffit dans les deux cas essayés. Le n° 18 du handball passe de 136 à 391 images suivies sur 432. La joueuse n° 16 du rugby est suivie jusqu'à l'image 530 sur 580.
