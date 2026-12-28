# Rugby, deuxième tentative : résultat de la mesure

Mesuré une seule fois, le 28 décembre 2026, selon les règles écrites avant dans [PROTOCOLE.md](PROTOCOLE.md). Dix matchs jamais vus, 60 joueurs, un clic par joueur sur la première image, sans numéro ni rappel. La nouvelle version est celle du commit `611c12e`.

**La nouvelle version gagne 1,4 point. Il en fallait 2 : nous gardons la version actuelle.**

| Match | Joueurs | Version actuelle : juste | ailleurs | Nouvelle version : juste | ailleurs |
|---|---|---|---|---|---|
| `k035` | 4 | 75,0 % | 14,6 % | 75,0 % | 14,6 % |
| `k060` | 7 | 76,9 % | 1,9 % | 82,1 % | 0,6 % |
| `k082` | 6 | 50,0 % | 11,6 % | 54,1 % | 11,6 % |
| `k195` | 2 | 99,1 % | 0,0 % | 99,1 % | 0,0 % |
| `k317` | 11 | 97,7 % | 0,0 % | 97,7 % | 0,0 % |
| `k327` | 5 | 72,7 % | 4,1 % | 89,7 % | 4,1 % |
| `k478` | 5 | 98,7 % | 0,0 % | 98,7 % | 0,0 % |
| `k543` | 11 | 99,5 % | 0,0 % | 99,5 % | 0,0 % |
| `k596` | 8 | 46,6 % | 1,7 % | 34,1 % | 3,7 % |
| `k725` | 1 | 35,6 % | 0,0 % | 35,6 % | 0,0 % |
| **Moyenne des matchs** | **60** | **75,2 %** | **3,4 %** | **76,5 %** | **3,5 %** |

« Juste » : part des images où le bon joueur est encadré. « Ailleurs » : part des images où un autre endroit est encadré à sa place.

## Ce que cela apprend

- **Le gain n'est pas sûr.** Trois joueurs sont mieux suivis (0 → 46 %, 11 → 36 % et 14 → 98 %), un recule un peu (100 → 90 %) et un est perdu (100 → 0 %) : la vérification du clic l'a échangé contre un voisin. En tirant les matchs au sort dix mille fois, le gain moyen va de -2,8 à +5,8 points.
- **La règle a servi.** Sur les extraits de réglage, la même version gagnait 3,5 points. Nous n'avons pas corrigé après coup l'erreur sur ce joueur : ces dix matchs auraient alors servi à régler.
- **Six joueurs sur 60 expliquent une grande part des pertes** : la version actuelle les suit sur moins de 5 % de leurs images, dès le départ ou presque.

## Et avec un second clic ?

La page web et la configuration permettent déjà de redonner le joueur quand le programme le perd. Nous avons estimé ce que cela apporte, **avec la version actuelle, sans rien changer au programme**. Un second clic, et un seul, est donné sur le joueur quand il est visible mais n'est plus encadré depuis une seconde.

| Matchs | Joueurs | Un clic : juste | ailleurs | Un second clic au besoin : juste | ailleurs | Joueurs qui en ont eu besoin |
|---|---|---|---|---|---|---|
| Les 10 matchs de cette mesure | 60 | 75,2 % | 3,4 % | **90,8 %** | 2,7 % | 14 |
| Les 4 matchs de la [première tentative](../rugby/RESULTAT.md) | 29 | 63,1 % | 1,3 % | **95,3 %** | 1,4 % | 9 |
| **Les 14 matchs** | **89** | **71,7 %** | **2,8 %** | **92,1 %** | **2,3 %** | **23** |

Ce score ne se compare pas aux autres : l'utilisateur aide le programme. C'est aussi une estimation plutôt favorable. Le clic simulé tombe exactement au centre du joueur, et les contacts de la piste reprise n'ont pas été revérifiés par le contour. Elle montre surtout que le détecteur voit bien le joueur : il manque au programme de savoir lequel c'est.

## Limites

- Des passages courts, de 5 à 10 secondes : plus faciles que les 17 secondes des autres mesures, car le joueur a moins le temps de sortir. Ces 75 % ne montrent donc pas un progrès par rapport aux 63 % et aux 47 % précédents : c'est le même programme.
- `k725` ne compte qu'un joueur suivi et `k195` deux, mais chaque match pèse autant dans la moyenne. Par joueur, le score passe de 79,5 à 80,3 %.
- Dans `k082`, un ralenti que le programme ne reconnaît pas comme un changement de plan commence vers l'image 197. Le passage a été coupé avant, à l'annotation.
- Les annotations sont faites à la main à partir des boîtes du détecteur : le score est un peu optimiste.
- Le score officiel du rugby reste celui du [test final](../test_final/RESULTAT.md) : 47,2 %.
- Ces dix matchs ont maintenant servi : ils ne pourront plus juger une future version comme des matchs nouveaux.

Le détail par joueur est dans [resultats/mesure.csv](resultats/mesure.csv). Le relais par le contour reste dans l'historique Git (commit `611c12e`) ; il a été retiré du programme, qui est donc inchangé.
