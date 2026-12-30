# Basketball et handball : couper les pistes aux contacts, règle écrite avant la mesure

Écrit le 30 décembre 2026, avant d'ouvrir une seule vidéo de la mesure.

**D'où vient l'idée.** Au basketball, le joueur est perdu surtout quand il en touche un autre : 84 % des points perdus commencent à un contact. Si les morceaux de suivi étaient toujours bien recollés, le score passerait de 73 à 88 %. Le problème est donc de recoller, pas de voir les joueurs.

**Ce que fait la version mesurée.** Le même réglage sert aux deux sports.

1. Le suivi habituel est calculé comme aujourd'hui.
2. Chaque piste est coupée à l'image où elle touche le plus un autre joueur (`arbitre.coupe_contact: 0.3`), si chaque morceau garde au moins 5 images.
3. L'arbitre réunit les morceaux qui se ressemblent : ressemblance 0,7, sans écart exigé, avec toutes les vues dégagées de chaque morceau.
4. Deux morceaux de la même piste reçoivent un petit avantage (`arbitre.continuite: 0.06`), car le plus souvent le suivi ne s'est pas trompé au contact.

**Différence avec l'essai du [rugby](rugby5.md), refusé.** Là-bas, il n'y avait pas l'avantage de continuité, le seuil de coupe était de 0,4 et un second détecteur servait de témoin.

**Ce que donnent les extraits déjà utilisés** (un clic sur la première image, juste / ailleurs, en %) :

| | Actuel | Version mesurée |
|---|---|---|
| Basketball, 13 extraits, 116 joueurs | 73,2 / 6,9 | 83,2 / 7,6 |
| Handball, 8 extraits, 79 joueurs | 82,4 / 3,7 | 84,2 / 3,9 |

Ces chiffres ne prouvent rien : ces extraits ont servi à choisir le réglage, parmi une trentaine de variantes, et plusieurs viennent des mêmes matchs. Au rugby, une idée voisine gagnait 4 points sur les extraits connus et rien sur des matchs neufs. Au basketball, les huit dernières variantes comparées (seuil 0,3 ou 0,4, huit vues ou toutes, avec ou sans continuité) donnent toutes entre 80 et 83 % : le gain ne dépend pas d'un réglage précis. Au handball, le gain vient surtout d'un extrait.

## La mesure

- **Basketball : cinq matchs.** Ce sont les cinq matchs de la partie « test » de SportsMOT jamais ouverts ici. Une séquence d'au moins 500 images est tirée au sort dans chacun (graine 20261229) : `v_42VrMbd68Zg_c004`, `v_6OLC1-bhioc_c009`, `v_6oTxfzKdG6Q_c004`, `v_7FTsO8S3h88_c008`, `v_82WN8C8qJmI_c014`. On prend les 500 premières images.
- **Handball : cinq matchs.** Les vidéos de `scampion/handball_video_sequences` sont tirées au sort avec la même graine. On garde les cinq premières qui ont au moins 350 images et viennent de matchs différents, jamais vus ici (salle et maillots). On prend 500 images au plus. L'ordre du tirage est dans `basket_hand/tirage.json`.
- **Une vidéo est écartée seulement** si elle ne montre pas de jeu, si le plan change ou si l'on ne peut pas suivre cinq joueurs à l'œil. Au basketball, elle est alors remplacée par une autre séquence du même match, tirée au sort. Chaque vidéo écartée est signalée, avec la raison.
- **Les annotations.** Faites à la main par Claude, à partir des boîtes du détecteur, et publiées avant de lancer le moindre suivi. Les images où la position d'un joueur n'est pas sûre ne comptent pas. Un joueur connu sur moins de 50 images est retiré. Le score est donc un peu optimiste, pour les deux versions.
- **Une seule mesure**, avec le programme figé dans Git : version actuelle, puis version ci-dessus. Un clic au centre de chaque joueur connu à la première image, sans numéro ni rappel. Un calcul n'est relancé que s'il a planté.
- Les 12 matchs du test final ne servent pas, et le test final n'est pas refait.

**La décision, sport par sport.** La nouvelle version est adoptée si, en moyenne sur les cinq matchs, les images justes montent d'au moins 2 points sans hausse des images ailleurs. Sinon, le programme actuel reste pour ce sport. Le résultat est publié dans les deux cas. Le score officiel reste celui du test final. Football et rugby ne changent pas.

## Le résultat

Mesuré une seule fois, le 30 décembre 2026 : dix passages, 101 joueurs. Les [annotations](basket_hand/annotations/LISEZMOI.md) ont été publiées avant le calcul, dans le commit e196b4f. Les vingt calculs sont allés au bout du premier coup. Une séquence de basketball a été remplacée et deux vidéos de handball écartées : les raisons sont dans le même dossier.

| Basketball | Joueurs | Actuel : juste / ailleurs | Coupe : juste / ailleurs |
|---|---|---|---|
| `b_42Vr` | 10 | 51,2 / 4,2 | 70,5 / 15,2 |
| `b_6OLC` | 8 | 79,5 / 9,6 | 82,6 / 9,2 |
| `b_6oTx` | 8 | 83,8 / 0,6 | 93,1 / 5,0 |
| `b_7FTs` | 9 | 83,3 / 8,4 | 88,5 / 7,7 |
| `b_82W4` | 9 | 68,3 / 10,4 | 85,4 / 7,5 |
| **Moyenne** | **44** | **73,2 / 6,6** | **84,0 / 8,9** |

| Handball | Joueurs | Actuel : juste / ailleurs | Coupe : juste / ailleurs |
|---|---|---|---|
| `h_1060` | 11 | 89,9 / 8,2 | 89,9 / 8,2 |
| `h_38c6` | 11 | 81,4 / 4,5 | 81,4 / 5,0 |
| `h_3b59` | 11 | 71,6 / 2,8 | 79,9 / 3,3 |
| `h_4226` | 13 | 79,7 / 0,1 | 78,0 / 0,1 |
| `h_692f` | 11 | 72,7 / 2,3 | 67,7 / 3,0 |
| **Moyenne** | **57** | **79,0 / 3,6** | **79,4 / 3,9** |

Chiffres en %. Pour refaire ces tableaux : `python banc/basket_hand/mesurer.py bilan`.

**Handball : la nouvelle version n'est pas adoptée.** Le gain est de 0,3 point (intervalle à 95 % : −2,9 à +4,7). Quatre joueurs gagnent plus de 10 points, trois en perdent plus de 10.

**Basketball : la règle n'est pas remplie, malgré un gain net.** Les images justes montent de 10,8 points (intervalle à 95 % : +5,2 à +16,4), dans les cinq matchs. Douze joueurs gagnent plus de 10 points, aucun n'en perd plus de 10. Mais les images ailleurs montent de 6,6 à 8,9 %, et la règle refusait toute hausse. Le programme garde donc son comportement. `arbitre.coupe_contact` et `arbitre.continuite` restent des options, éteintes par défaut.

**D'où vient la hausse des images ailleurs au basketball.** Surtout de trois joueurs que le programme actuel perd déjà : deux dans `b_42Vr` (4 % et 0 % d'images justes dans les deux versions), un dans `b_6oTx` (37 %, puis 55 %). Au lieu d'écrire `PERDU`, la nouvelle version montre quelqu'un d'autre. Dans les trois autres matchs, les images ailleurs baissent. Cette lecture est faite après la mesure : elle ne change pas la décision.

**Au rendu, le choix se fait à l'œil** (décision de Cephas, le 30 décembre 2026, après la mesure). La configuration de la vidéo officielle de basketball crée une vidéo avec chaque version (`arbitre.garder: deux`), et nous gardons la meilleure. Aucun score ne tient compte de ce choix.
