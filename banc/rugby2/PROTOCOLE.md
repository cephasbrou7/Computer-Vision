# Rugby, deuxième tentative : reprendre le joueur par son contour

Écrit le 28 décembre 2026, avant de noter la moindre version nouvelle. La [première tentative](../rugby/RESULTAT.md) n'avait rien donné. Celle-ci change d'approche, au rugby seulement. Le football, le handball et le basketball ne changent pas.

## Ce que montre l'analyse des échecs

Nous avons repris les 12 extraits déjà utilisés (90 joueurs), sans aucune nouvelle correction. Le détecteur voit le joueur sur 98 % des images, et le programme suit le bon joueur sur 78 %. La perte vient donc de la suite donnée à chaque piste, pas de la détection. Deux cas reviennent :

- le joueur cliqué est à moitié caché, ou n'est pas encore suivi au moment du clic ;
- sa piste s'arrête dans un regroupement et repart quelques images plus tard sous un autre numéro.

Un contrôle à la main sur 9 joueurs perdus a montré que SAM 2.1, parti du clic, reste souvent sur le bon joueur là où les boîtes se perdent. Ce contrôle a servi à choisir l'idée ; il ne compte pas comme une mesure.

## L'idée

Quand la piste du joueur s'arrête dans l'image, le contour continue de suivre le joueur pendant quelques secondes. S'il se pose durablement sur une nouvelle piste, le programme la reprend, comme si l'utilisateur avait donné un second clic. Le contour vérifie aussi le premier clic.

## Les essais

- Au plus **trois versions** sont notées sur les 12 extraits. Chacune est notée ici, qu'elle marche ou non.
- La meilleure est retenue si « juste » monte d'au moins 2 points en moyenne et si « ailleurs » n'augmente pas de plus d'un point. Sinon, on s'arrête là, sans mesure.
- Les trois matchs de rugby du test final ne servent à rien ici.

## La mesure

- **Dix matchs jamais vus**, un passage chacun, tirés de la catégorie « tackling » de Kinetics-700 : des vidéos YouTube de 10 secondes au plus. Les 750 vidéos de cette catégorie ont été mélangées au hasard (graine 2026). Nous gardons les dix premières qui montrent un vrai match de rugby, filmé directement (pas un écran refilmé), avec au moins cinq joueurs reconnaissables et au moins 150 images sans changement de plan.
- Ce tri s'est fait sur deux images par vidéo, sans lancer le programme. Rangs retenus : 35, 60, 82, 195, 317, 327, 478, 537, 543 et 596.
- Changement noté avant toute mesure : à l'annotation, le rang 537 s'est révélé être un écran refilmé (bords noirs, image penchée). La règle ci-dessus l'exclut, il est remplacé par le suivant valable, le rang 725.
- Les annotations sont faites avant de lancer le suivi, avec les règles du test final : un clic au centre de chaque joueur visible à la première image, sans numéro ni rappel. Un joueur connu sur moins de 50 images est retiré. Une vidéo où l'on ne peut suivre personne à l'œil est écartée et signalée.
- La version actuelle et la nouvelle, figée dans Git, sont mesurées une fois chacune.

## La décision

La nouvelle version est adoptée si, en moyenne sur les passages, « juste » monte d'au moins 2 points et si « ailleurs » n'augmente pas de plus d'un point. Sinon, la version actuelle reste. Le résultat est publié dans les deux cas. Le score officiel du rugby au test final (47 %) ne sera pas remplacé par celui-ci, car les matchs sont différents.
