# Rugby : entraîner le détecteur, règle écrite avant l'essai

Écrit le 28 décembre 2026, avant l'entraînement.

**Pourquoi.** Sur 22 extraits déjà utilisés (150 joueurs), 20 des 23 points perdus commencent quand le joueur est collé à un autre ou n'a plus de boîte sûre. Sur 126 images où sa boîte manque brièvement, le détecteur actuel en trouve une au bon endroit dans 50 % des cas. RF-DETR Large, plus gros, fait pareil (50 %), et agrandir la zone n'aide presque pas (52 %).

**L'essai.** RF-DETR Medium, affiné sur des images de rugby et sur des foules (`scripts/entrainer_detecteur.py`). Un seul entraînement est prévu, avec les réglages du script. Rien d'autre ne change dans le programme.

**Étape 1, réglage.** Les 12 extraits des deux premières tentatives. On règle au plus un seuil de confiance, parmi trois valeurs. On continue si le score gagne au moins 2 points, sans hausse des images ailleurs.

**Étape 2, contrôle.** Les 10 autres extraits, une seule fois, avec la même exigence.

**Étape 3, mesure.** De nouveaux matchs, jamais mesurés, annotés avant de lancer la nouvelle version. Une seule mesure. La version est adoptée si elle gagne au moins 2 points sans hausse des images ailleurs. Le résultat est publié dans tous les cas.

**Limites connues.** Les réponses attendues ont été annotées avec les boîtes du détecteur actuel, ce qui l'avantage. Les trois matchs de rugby du test final ne servent à rien ici. Les 47 % restent le score officiel. Les trois autres sports gardent le détecteur actuel.

## Résultat (28 décembre 2026) : pas adopté

**Entraînement.** Un seul, sur Colab. Images de rugby : « RL 2 » de RugbyML, version 1, sur Roboflow (CC BY 4.0), 1 354 images. Sur 90 images de vidéos mises de côté, il trouve bien plus de joueurs :

| | Actuel, confiance 0,3 | Entraîné, confiance 0,4 |
|---|---|---|
| Joueurs collés trouvés (243) | 64 % | 77 % |
| Joueurs dégagés trouvés (1 426) | 80 % | 93 % |
| Cadres en trop près des joueurs | 1,9 % | 3,3 % |

Ces vidéos ont servi à choisir la meilleure sauvegarde pendant l'entraînement, ce qui avantage un peu le détecteur entraîné.

**Seuil.** `suivi.confiance_nouvelle`, parmi 0,4, 0,5 et 0,6 : 0,6 retenu, choisi sans la vérification par contour ni les numéros, trop longues à refaire trois fois.

**Suivi du joueur cliqué, programme complet** (images justes / images ailleurs) :

| | Actuel | Détecteur entraîné |
|---|---|---|
| Étape 1, 12 extraits de réglage | 78,4 % / 4,5 % | 82,4 % / 2,6 % |
| Étape 2, 10 autres extraits, une seule fois | 75,2 % / 3,4 % | 75,7 % / 3,6 % |

L'étape 2 demandait au moins 2 points de plus, sans hausse des images ailleurs. La règle n'est pas remplie : le programme garde le détecteur actuel, et l'étape 3 n'est pas lancée.

**Ce qu'on en retient.** Sur les 150 joueurs, 17 sont nettement mieux suivis et 16 nettement moins bien (plus de 10 points d'écart). Mieux voir les joueurs ne suffit donc pas : l'erreur restante vient surtout de savoir qui est qui après un contact.
