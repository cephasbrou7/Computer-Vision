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

## Limites

- Les annotations faites pour ce projet partent du même détecteur que le programme. Les joueurs qu'il ne voit pas et les moments confus ne sont pas notés : le score est donc un peu optimiste sur ces passages.
- Les deux vidéos de rugby avaient déjà été regardées, sans servir aux réglages. Elles viennent du même tournoi que la vidéo de réglage.
- Les deux passages TeamTrack viennent d'un match déjà essayé, à d'autres moments.
