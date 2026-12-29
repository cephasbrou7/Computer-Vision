# Résultat du test final

Mesuré une seule fois, le 25 et le 26 décembre 2026, avec le programme figé. Règles : [PROTOCOLE.md](PROTOCOLE.md). « Juste » est la part d'images où le bon joueur est suivi, « ailleurs » (entre parenthèses) la part d'images où le programme montre un autre endroit.

| Passage | Sport | Joueurs | Figée | Réglages communs | Suivi seul |
| --- | --- | --- | --- | --- | --- |
| `foot_iF9b` | football | 7 | 72,9 % (0,1 %) | 72,9 % (0,3 %) | 72,9 % (0,1 %) |
| `foot_1UDU` | football | 9 | 99,6 % (0,2 %) | 94,1 % (0,2 %) | 65,7 % (4,2 %) |
| `foot_foGD` | football | 9 | 86,9 % (10,7 %) | 85,9 % (10,7 %) | 75,8 % (10,7 %) |
| `basket_2BhB` | basketball | 4 | 66,8 % (4,0 %) | 66,8 % (4,0 %) | 22,6 % (12,5 %) |
| `basket_A4OJ` | basketball | 10 | 76,5 % (3,5 %) | 76,5 % (3,5 %) | 40,7 % (2,5 %) |
| `basket_9kab` | basketball | 5 | 79,8 % (4,4 %) | 79,8 % (4,4 %) | 48,8 % (3,0 %) |
| `hand_3f07` | handball | 11 | 91,5 % (5,1 %) | 83,0 % (18,3 %) | 74,0 % (12,6 %) |
| `hand_34c3` | handball | 11 | 79,6 % (7,7 %) | 72,1 % (14,6 %) | 48,0 % (26,1 %) |
| `hand_3943` | handball | 13 | 88,5 % (9,3 %) | 88,5 % (9,3 %) | 84,7 % (9,0 %) |
| `rug_uru` | rugby | 6 | 63,6 % (2,4 %) | 63,6 % (2,4 %) | 42,9 % (3,9 %) |
| `rug_sudf` | rugby | 3 | 3,4 % (0,0 %) | 3,4 % (0,0 %) | 3,4 % (0,0 %) |
| `rug_lyon` | rugby | 7 | 74,5 % (11,1 %) | 74,5 % (11,1 %) | 83,3 % (0,0 %) |
| **Football** | | 25 | 86,5 % (3,6 %) | 84,3 % (3,7 %) | 71,5 % (5,0 %) |
| **Handball** | | 35 | 86,5 % (7,4 %) | 81,2 % (14,1 %) | 68,9 % (15,9 %) |
| **Basketball** | | 19 | 74,4 % (4,0 %) | 74,4 % (4,0 %) | 37,4 % (6,0 %) |
| **Rugby** | | 16 | 47,2 % (4,5 %) | 47,2 % (4,5 %) | 43,2 % (1,3 %) |
| **Moyenne des sports** | | 95 | **73,6 % (4,9 %)** | **71,7 % (6,6 %)** | **55,2 % (7,0 %)** |

Intervalle à 95 % de la moyenne : de 67,7 à 79,3 % pour la version figée, de 65,5 à 77,9 % avec des réglages communs, de 49,2 à 61,0 % pour le suivi seul. Écart entre la version figée et les réglages communs : de +0,1 à +4,0 points. Écart avec le suivi seul : de +13,4 à +23,3 points.

Précision ajoutée le 29 décembre 2026 : ces intervalles tirent au sort les joueurs, mais gardent les mêmes matchs. En tirant aussi les matchs, celui de la version figée va de 62 à 84 %. C'est ce chiffre qu'il faut citer pour parler d'autres matchs. Les scores ne changent pas.

Sur 95 joueurs, 58 sont suivis correctement dans au moins 95 % des images, et 17 dans moins de la moitié.

## Ce que nous en concluons

- **Au football, au basketball et au handball, le programme marche aussi bien sur des matchs nouveaux que sur le banc** : 82,4 % en moyenne sur ces trois sports, contre 81,3 % sur le banc.
- **Au rugby, non.** Le score tombe à 47,2 %, contre 83,7 % sur le banc. Le banc n'avait que deux vidéos d'un même tournoi, ce qui donnait une image trop favorable.
- **Les réglages par sport aident un peu, sans être indispensables** : +1,9 point en moyenne, et moins d'images au mauvais endroit (4,9 % contre 6,6 %). Ce gain vient surtout de trois joueurs sur 95 : il reste fragile. Dans aucun sport les réglages communs ne font mieux, donc nous gardons les réglages actuels.
- **L'architecture apporte beaucoup** : +18,4 points par rapport au suivi seul. Seule exception, `rug_lyon` : la vérification des contacts y échange à tort un joueur avec son coéquipier.

## Pourquoi le rugby échoue

- `rug_sudf` : la caméra tourne vite dès le début et les joueuses sortent du champ avant d'être vues une seconde. Elles reviennent peu après sans être reconnues, et le programme écrit `PERDU`. Trois joueuses seulement comptent, car les autres sont connues sur moins de 50 images.
- `rug_uru` : les joueurs sont presque tout le temps dans un regroupement. Dans 70 % des images, on ne sait pas dire où ils sont.

## Limites

- Trois matchs par sport : un écart de quelques points peut venir du hasard. L'intervalle tient compte des joueurs, pas du choix des matchs.
- Les annotations partent des boîtes du détecteur, ce qui rend le score un peu optimiste. Elles ont été faites par Claude, qui a aussi écrit le programme.
- Aucun réglage n'a été modifié après cette mesure. Ces douze matchs ne doivent servir ni à régler ni à entraîner.
