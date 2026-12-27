# Rugby : résultat de la mesure

Mesuré une seule fois, le 26 décembre 2026, selon les règles écrites avant dans [PROTOCOLE.md](PROTOCOLE.md). Quatre matchs jamais vus, 29 joueurs, un clic par joueur sur la première image, sans numéro ni rappel.

**La nouvelle version ne fait pas mieux : nous gardons la version actuelle.**

| Match | Joueurs | Version actuelle : juste | ailleurs | Nouvelle version : juste | ailleurs |
|---|---|---|---|---|---|
| Uruguay-Chili 2023 | 7 | 82,7 % | 0,0 % | 82,7 % | 0,0 % |
| Uruguay-Argentine XV 2016 | 14 | 85,1 % | 0,5 % | 85,1 % | 0,1 % |
| Argentine-Fidji 2017 | 6 | 33,6 % | 3,5 % | 33,6 % | 3,5 % |
| Uruguay-Canada 2017 | 2 | 50,9 % | 1,3 % | 50,9 % | 1,3 % |
| **Moyenne des matchs** | **29** | **63,1 %** | **1,3 %** | **63,1 %** | **1,2 %** |

Il fallait au moins 2 points de plus sur « juste ». Il n'y en a aucun. « Ailleurs » baisse à peine, à cause d'un seul joueur.

## Ce que cela apprend

- **Le gain vu au réglage ne se retrouve pas.** Il venait de deux extraits sur huit. Sans cette mesure, nous aurions gardé des réglages qui n'apportent rien.
- **Le rugby n'échoue pas partout.** Sur les deux matchs filmés de loin, où les joueurs restent dans l'image, le programme suit bien le joueur (83 et 85 %). Sur les deux matchs filmés de près, il tombe à 34 et 51 %.
- **Le défaut principal est le retour dans le champ.** Quand le joueur sort de l'image ou disparaît dans une mêlée moins d'une seconde après le clic, le programme l'a trop peu vu pour le reconnaître ensuite. C'est le cas de trois joueurs suivis à 2 % ou moins, comme dans `rug_sudf` au [test final](../test_final/RESULTAT.md).
- **Deux joueurs très petits ne sont pas proposés au clic** sur la première image d'Uruguay-Argentine : ils comptent pour 0 %.

Pour l'utilisateur, le remède existe déjà : cliquer sur une image où le joueur reste visible, puis le redonner par un second clic quand le programme écrit `PERDU`. Ce score est mesuré sans cette aide.

## Limites

- Quatre passages de 500 images, dont un avec deux joueurs seulement : la moyenne dépend beaucoup de chaque match.
- Les annotations sont faites à la main à partir des boîtes du détecteur : le score est un peu optimiste. Les joueurs cachés au départ dans une mêlée ou une touche n'y sont pas.
- Ce score ne remplace pas les 47,2 % du test final, mesurés sur d'autres matchs avec la même version. Les sept matchs vont de 3 à 85 %, avec une moyenne de 56 %.
- Ces quatre matchs ont maintenant servi : ils ne pourront plus juger une future version comme des matchs nouveaux.

Le détail par joueur est dans [resultats/mesure.csv](resultats/mesure.csv). Le code de la version refusée reste dans l'historique Git (commit `64066c4`) ; il a été retiré du programme, qui est donc inchangé.
