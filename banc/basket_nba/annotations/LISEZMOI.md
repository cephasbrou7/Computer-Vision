# Annotations des 12 matchs NBA

Une ligne par joueur et par image : `image, joueur, x, y, largeur, hauteur, 1, 1, 1`. Les images commencent à 1, les positions sont en pixels sur la vidéo d'origine (960 × 540, 30 images par seconde). Une ligne à zéro veut dire « position inconnue » : elle ne compte pas dans la note.

Les cadres viennent du détecteur du programme. Les noms ont été posés par Claude en regardant une image sur 12, puis relus sur une planche par joueur. Dès que le joueur est trop caché pour être reconnu, la position est notée inconnue. Seuls les joueurs visibles à la première image sont annotés, parce que c'est là que le programme reçoit le clic. Ces annotations ont été finies et publiées avant de lancer le moindre suivi.

| Extrait | Fichier du jeu F-16-NBA | Images |
|---|---|---|
| n_0002 | 0022400002_100 | 350 |
| n_0085 | 0022400085_361 | 318 |
| n_0146 | 0022400146_156 | 370 |
| n_0159 | 0022400159_14 | 351 |
| n_0189 | 0022400189_611 | 293 |
| n_0193 | 0022400193_387 | 259 |
| n_0215 | 0022400215_61 | 353 |
| n_0222 | 0022400222_171 | 269 |
| n_0227 | 0022400227_396 | 331 |
| n_0235 | 0022400235_539 | 396 |
| n_0236 | 0022400236_687 | 350 (coupé au changement de plan) |
| n_0268 | 0022400268_266 | 285 (coupé au changement de plan) |

Extraits écartés, avant tout suivi :

- 0022400146_555 : 209 images seulement avant le changement de plan (il en faut 240).
- 0022400146_472 : trois joueurs seulement à la première image.
- 0022400215_501 : 221 images seulement.
- Les autres extraits essayés avant ceux du tableau ne commencent pas par la caméra large, ou changent de plan avant 240 images.
