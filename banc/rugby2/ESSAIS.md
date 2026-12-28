# Rugby, deuxième tentative : les versions essayées

**Depuis, la mesure sur dix matchs jamais vus n'a donné que 1,4 point de gain, pour 2 exigés : la version retenue ici n'est pas adoptée.** Voir [RESULTAT.md](RESULTAT.md). Le relais n'existe plus dans le programme ; il est dans l'historique Git (commit `611c12e`).

Règles : [PROTOCOLE.md](PROTOCOLE.md). Les 12 extraits sont ceux de la première tentative : les 8 de réglage et les 4 de l'ancienne mesure, 90 joueurs en tout. Ils ont tous déjà servi : ces scores choisissent une version, ils ne prouvent rien.

## Ce qui a été construit

- **Relais** (`contour.relais`, module `suivi_joueur/relais.py`) : la piste du joueur s'arrête au milieu de l'image ; SAM 2.1 repart de sa dernière boîte et suit sa silhouette pendant 3,5 secondes au plus. Si elle reste posée sur une piste née entre-temps (au moins 8 images, 70 % d'accord), cette piste est reprise.
- **Clic vérifié** (`suivi.clic_contour`) : déjà utilisé au handball. Le contour vérifie quel joueur est sous le clic.

## Les versions notées

| Version | Juste | Ailleurs | Décision |
|---|---|---|---|
| Actuelle | 78,4 % | 4,5 % | |
| 1. Relais seul, à tout moment | 80,2 % | 5,9 % | Trop d'erreurs en plus (+1,4 point, limite 1) |
| 2. Relais pendant les 2 premières secondes de suivi, et clic vérifié | 81,9 % | 4,8 % | **Retenue** |

La version 1 retrouvait deux joueurs perdus juste après le clic, mais elle se trompait souvent quand un joueur déjà bien suivi disparaissait plus tard : le contour glissait sur un voisin. D'où la limite de 2 secondes. Avant cela, nous avions aussi demandé au contour de refaire le chemin à l'envers pour confirmer chaque reprise. Cette vérification n'a tourné que sur une partie des extraits : elle supprimait les bonnes reprises avec les mauvaises, elle a été abandonnée.

La troisième version permise n'a pas été utilisée : la deuxième respecte la règle fixée d'avance.

## La version retenue, extrait par extrait

| Extrait | Avant : juste | ailleurs | Après : juste | ailleurs |
|---|---|---|---|---|
| Espagne-Chine 2016, passage 1 | 62,9 % | 31,1 % | 62,9 % | 31,1 % |
| Espagne-Chine 2016, passage 2 | 95,5 % | 0,1 % | 95,5 % | 0,1 % |
| Montevideo 2024, hommes dimanche V1 | 71,0 % | 10,9 % | 71,0 % | 20,1 % |
| Montevideo 2024, hommes samedi V2 | 87,1 % | 0,4 % | 96,5 % | 0,4 % |
| Montevideo 2024, hommes samedi V3 | 86,7 % | 5,0 % | 96,8 % | 0,1 % |
| Montevideo 2024, femmes samedi V2 | 94,8 % | 0,0 % | 94,8 % | 0,0 % |
| Punta del Este 2019, n° 20 | 91,5 % | 0,8 % | 91,5 % | 0,8 % |
| Punta del Este 2019, n° 21 | 98,3 % | 0,0 % | 98,3 % | 0,0 % |
| Uruguay-Chili 2023 | 82,7 % | 0,0 % | 94,9 % | 0,0 % |
| Uruguay-Argentine XV 2016 | 85,1 % | 0,5 % | 96,1 % | 0,5 % |
| Argentine-Fidji 2017 | 33,6 % | 3,5 % | 33,6 % | 3,5 % |
| Uruguay-Canada 2017 | 50,9 % | 1,3 % | 50,9 % | 1,3 % |
| **Moyenne** | **78,4 %** | **4,5 %** | **81,9 %** | **4,8 %** |

Tout le gain vient de cinq joueurs sur 90, retrouvés dès le départ : trois grâce au clic vérifié (0 → 80 %, 0 → 84 % et 0 → 70 % d'images justes), deux grâce au relais (4 → 98 % et 11 → 97 %). Un joueur est aggravé : sur « hommes dimanche V1 », le clic vérifié choisit un voisin, suivi à tort 65 % du temps au lieu de 10 %.

Ce qui n'est pas réglé : le joueur qui sort de l'image et revient bien plus tard (Argentine-Fidji, Uruguay-Canada). Le contour ne peut pas le suivre hors de l'image.

Ces notes ont été calculées avec un outil qui garde les contours déjà faits. La mesure passe, elle, par le programme complet.
