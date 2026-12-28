# Rugby : entraîner le détecteur, règle écrite avant l'essai

Écrit le 28 décembre 2026, avant l'entraînement.

**Pourquoi.** Sur 22 extraits déjà utilisés (150 joueurs), 20 des 23 points perdus commencent quand le joueur est collé à un autre ou n'a plus de boîte sûre. Sur 126 images où sa boîte manque brièvement, le détecteur actuel en trouve une au bon endroit dans 50 % des cas. RF-DETR Large, plus gros, fait pareil (50 %), et agrandir la zone n'aide presque pas (52 %).

**L'essai.** RF-DETR Medium, affiné sur des images de rugby et sur des foules (`scripts/entrainer_detecteur.py`). Un seul entraînement est prévu, avec les réglages du script. Rien d'autre ne change dans le programme.

**Étape 1, réglage.** Les 12 extraits des deux premières tentatives. On règle au plus un seuil de confiance, parmi trois valeurs. On continue si le score gagne au moins 2 points, sans hausse des images ailleurs.

**Étape 2, contrôle.** Les 10 autres extraits, une seule fois, avec la même exigence.

**Étape 3, mesure.** De nouveaux matchs, jamais mesurés, annotés avant de lancer la nouvelle version. Une seule mesure. La version est adoptée si elle gagne au moins 2 points sans hausse des images ailleurs. Le résultat est publié dans tous les cas.

**Limites connues.** Les réponses attendues ont été annotées avec les boîtes du détecteur actuel, ce qui l'avantage. Les trois matchs de rugby du test final ne servent à rien ici. Les 47 % restent le score officiel. Les trois autres sports gardent le détecteur actuel.
