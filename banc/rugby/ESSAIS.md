# Rugby : les quatre corrections essayées

Écrit le 26 décembre 2026, avant d'avoir ouvert les vidéos de mesure. Les règles sont dans [PROTOCOLE.md](PROTOCOLE.md).

**Depuis, la mesure sur quatre matchs jamais vus n'a montré aucun gain : les corrections 3 et 4 ne sont pas adoptées.** Voir [RESULTAT.md](RESULTAT.md). Les réglages cités ici n'existent plus dans le programme ; ils sont dans l'historique Git (commit `64066c4`).

## Les extraits de réglage

Huit extraits, 61 joueurs suivis après un clic sur la première image. Les annotations sont faites à la main à partir des boîtes du détecteur. L'extrait d'Uruguay-Canada 2018 prévu au protocole a été écarté : les joueurs y sont trop flous pour savoir qui est qui.

| Extrait | Images | Version actuelle : juste | ailleurs | Nouvelle version : juste | ailleurs |
|---|---|---|---|---|---|
| Espagne-Chine 2016, passage 1 | 498 | 62,9 % | 31,1 % | 69,2 % | 3,9 % |
| Espagne-Chine 2016, passage 2 | 498 | 95,5 % | 0,1 % | 93,7 % | 0,0 % |
| Montevideo 2024, hommes dimanche V1 | 498 | 71,0 % | 10,9 % | 75,6 % | 1,6 % |
| Montevideo 2024, hommes samedi V2 | 248 | 87,1 % | 0,4 % | 87,1 % | 0,4 % |
| Montevideo 2024, hommes samedi V3 | 278 | 86,7 % | 5,0 % | 86,7 % | 5,0 % |
| Montevideo 2024, femmes samedi V2 | 498 | 94,8 % | 0,0 % | 94,8 % | 0,0 % |
| Punta del Este 2019, n° 20 | 498 | 91,5 % | 0,8 % | 91,0 % | 0,8 % |
| Punta del Este 2019, n° 21 | 268 | 98,3 % | 0,0 % | 98,3 % | 0,0 % |
| **Moyenne** | | **86,0 %** | **6,0 %** | **87,1 %** | **1,5 %** |

« Juste » : part des images où le bon joueur est encadré. « Ailleurs » : part des images où un autre est encadré à sa place.

## D'où viennent les pertes

- Dans un contact, ou quand le joueur sort de l'image, sa piste glisse sur un voisin et continue sur lui.
- À son retour, le joueur n'est pas reconnu, parce qu'un coéquipier lui ressemble presque autant.
- Deux joueurs sont cachés par un autre au moment du clic : le suivi part du mauvais joueur. Ce défaut n'a pas été corrigé.

## Les essais

| Correction | Résultat | Décision |
|---|---|---|
| 1. Tenir compte de l'endroit où le joueur revient (`arbitre.trajet`, 0,05 et 0,1) | Aide deux extraits, mais réunit plus souvent deux coéquipiers ailleurs. Avec les corrections 3 et 4 : 85,5 % sur les quatre premiers extraits, contre 85,3 %, et « ailleurs » passe de 3,1 à 4,9 % | Écartée |
| 2. Accepter que deux boîtes posées sur le même joueur se recouvrent quelques images | Utile seulement quand les contacts ne sont pas vérifiés. Sinon : 85,9 % au lieu de 86,0 % | Écartée |
| 3. Couper plus tôt une piste où l'on lit deux numéros (`numeros.votes_coupe`, 3,2 → 2,4) | Avec la correction 4 : 87,1 % au lieu de 86,9 %, et « ailleurs » 1,5 % au lieu de 4,6 % | Gardée |
| 4. Couper une piste dont le maillot change (`contour.maillot_change`, 0,5 et 0,6) | À 0,5 : 86,9 % et 4,6 % ailleurs. À 0,6, trop de coupes : 85,5 % | Gardée à 0,5 |

Le gain porte surtout sur « ailleurs » : le programme suit moins souvent un autre joueur, et dit plus souvent qu'il a perdu le sien. Il vient de deux extraits sur huit.
