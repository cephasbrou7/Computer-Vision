# Banc de mesure

Treize passages tirés au sort (graine 20261223), dans quatre sports. Ils servent uniquement à comparer deux versions du programme. **Ne jamais régler ni entraîner dessus.** Les matchs entiers sont réservés, pas seulement les passages : la liste est dans [`passages.yaml`](passages.yaml).

```bash
pip install pandas pyarrow
python scripts/banc_mesure.py preparer                    # télécharge et découpe les passages
python scripts/banc_mesure.py mesurer --nom ma-version    # écrit banc/resultats/ma-version.csv
python scripts/banc_mesure.py comparer actuel ma-version
```

`preparer` télécharge environ 1,3 Go. Il faut aussi `ffmpeg`. Les deux vidéos de rugby sont à déposer à la main dans `donnees/banc/sources/` ; leurs noms sont dans `passages.yaml`.

## Ce qui est mesuré

On simule un clic sur chaque joueur annoté et visible à la première image.

- **Juste** : part des images où le joueur est présent et où la boîte suivie recouvre la sienne avec un IoU d'au moins 0,5.
- **Ailleurs** : part des images de la vidéo où le programme montre un endroit où le joueur n'est pas. Une absence ne compte qu'à plus de 10 images d'une présence annotée.

Chaque passage pèse autant dans son sport, et chaque sport pèse autant dans la moyenne.

## D'où viennent les bonnes réponses

- **Football, et deux passages de handball** : annotations officielles de SoccerTrack v2 et de TeamTrack. Ces vidéos montrent tout le terrain. On y découpe une image qui suit le jeu, comme le ferait un caméraman : les joueurs sortent donc du champ et reviennent.
- **Les huit autres passages** : annotations faites pour ce projet, dans [`annotations/`](annotations/). Les boîtes viennent du détecteur ; l'identité de chaque joueur a été choisie sur les images, puis contrôlée sur des planches de vignettes.

Format : `image,joueur,x,y,largeur,hauteur,1,1,1`, en pixels sur 1280 × 720. Une ligne `0,0,0,0` veut dire qu'on ne sait pas où est le joueur, par exemple dans une mêlée. Ces images ne comptent ni pour ni contre le programme.

## Résultats

| Passage | Sport | Joueurs | Sans numéros, juste (ailleurs) | Version actuelle, numéros lus |
| --- | --- | --- | --- | --- |
| `foot_128057` | football | 18 | 81,5 % (0,0 %) | 89,3 % (0,0 %) |
| `foot_132831` | football | 21 | 42,8 % (7,7 %) | 51,3 % (10,1 %) |
| `foot_117093` | football | 17 | 90,3 % (0,0 %) | 99,7 % (0,7 %) |
| `hand_400ab028` | handball | 9 | 78,3 % (0,0 %) | 89,0 % (0,0 %) |
| `hand_5b140508` | handball | 6 | 98,9 % (3,1 %) | 98,9 % (3,1 %) |
| `hand_v337355822` | handball | 9 | 66,4 % (1,2 %) | 66,4 % (1,2 %) |
| `hand_tt_660-690` * | handball | 15 | 72,2 % (0,5 %) | 72,2 % (0,5 %) |
| `hand_tt_570-600` * | handball | 14 | 56,9 % (16,8 %) | 56,9 % (16,8 %) |
| `v_bQNDRprvpus_c008` | basketball | 9 | 77,6 % (0,8 %) | 88,2 % (0,8 %) |
| `v_BdD9xu0E2H4_c013` | basketball | 10 | 54,7 % (9,7 %) | 75,6 % (7,7 %) |
| `v_aVfJwdQxCsU_c001` | basketball | 3 | 80,6 % (0,0 %) | 80,6 % (0,0 %) |
| `rugby_f1` * | rugby | 7 | 62,2 % (2,6 %) | 69,1 % (2,6 %) |
| `rugby_f2` * | rugby | 5 | 98,3 % (0,0 %) | 98,3 % (0,0 %) |
| **Football** | | 56 | 71,6 % (2,6 %) | 80,1 % (3,6 %) |
| **Handball** | | 53 | 74,5 % (4,3 %) | 76,7 % (4,3 %) |
| **Basketball** | | 22 | 70,9 % (3,5 %) | 81,5 % (2,8 %) |
| **Rugby** | | 12 | 80,2 % (1,3 %) | 83,7 % (1,3 %) |
| **Moyenne des sports** | | 143 | 74,3 % (2,9 %) | **80,5 % (3,0 %)** |

\* Match ou vidéo déjà essayé auparavant, sans servir aux réglages.

La colonne « Sans numéros » a été mesurée avec les anciens réglages (`ecart` à 0,03, suivi plus strict au football). Avec eux et la lecture des numéros, la moyenne était de 77,4 % (2,8 %).

« Juste » est la part d'images où le bon joueur est suivi. « Ailleurs » est la part d'images où le programme montre un endroit où il n'est pas.

L'analyse est dans le [rapport](../docs/rapport.md).

## Limites

- Au handball (hors TeamTrack) et au rugby, on ne sait pas où est le joueur dans 43 à 68 % des images : il est sorti du champ, pris dans un regroupement, ou trop loin pour être reconnu. Ce sont souvent les moments les plus durs, et ils ne comptent pas. **Ces scores sont donc plus flatteurs que ceux du football et du basketball, et ne se comparent pas d'un sport à l'autre.** Ils servent à comparer deux versions entre elles. Au basketball, cette part est de 3 à 8 %.
- Les annotations faites pour ce projet partent du même détecteur que le programme. Un joueur qu'il ne voit pas à la première image n'est pas noté.
- Les boîtes de TeamTrack sont plus larges que celles du détecteur. Dans 8 à 12 % des cas, la bonne boîte est trouvée mais son IoU reste entre 0,3 et 0,5 : elle est alors comptée fausse.
- Les deux vidéos de rugby avaient déjà été regardées, sans servir aux réglages. Elles viennent du même tournoi que la vidéo de réglage.
- Les deux passages TeamTrack viennent d'un match déjà essayé, à d'autres moments.
