# Annotations de mesure

Faites à la main par Claude les 29 et 30 décembre 2026, avant de lancer le moindre suivi, à partir des boîtes du détecteur actuel (le score est donc un peu optimiste, pour les deux versions). Format MOT : image (à partir de 1), joueur, x, y, largeur, hauteur, 1, 1, 1. Une ligne à zéro signifie « joueur inconnu sur cette image » : elle ne compte pas.

La règle est dans [basket_hand.md](../../basket_hand.md). « Mesurés » : joueurs visibles à la première image, donc cliqués.

| Fichier | Vidéo | Images | Joueurs | Mesurés |
|---|---|---|---|---|
| `b_42Vr.txt` | SportsMOT `v_42VrMbd68Zg_c004` | 500 | 10 | 10 |
| `b_6OLC.txt` | SportsMOT `v_6OLC1-bhioc_c009` | 500 | 8 | 8 |
| `b_6oTx.txt` | SportsMOT `v_6oTxfzKdG6Q_c004` | 500 | 8 | 8 |
| `b_7FTs.txt` | SportsMOT `v_7FTsO8S3h88_c008` | 500 | 9 | 9 |
| `b_82W4.txt` | SportsMOT `v_82WN8C8qJmI_c004` | 500 | 10 | 9 |
| `h_692f.txt` | scampion `692f1412…` | 452 | 12 | 11 |
| `h_3b59.txt` | scampion `v3b59e3b2…` | 363 | 11 | 11 |
| `h_38c6.txt` | scampion `v38c6f4ec…` | 374 | 12 | 11 |
| `h_4226.txt` | scampion `4226f9f5…` | 427 | 13 | 13 |
| `h_1060.txt` | scampion `1060928e…` | 427 | 11 | 11 |

**Vidéos écartées, dans l'ordre du tirage :**

- Basketball, `v_82WN8C8qJmI_c014` : trois joueurs seulement sont visibles à la première image, donc trois clics possibles au lieu de cinq. Elle est remplacée par une autre séquence du même match, tirée au sort avec la même graine parmi celles de plus de 500 images (`c002`, `c003`, `c004`) : `c004`.
- Handball, `v34608de5…` : même match que `h_38c6` (même salle, mêmes maillots rouges et bleus, n° 22 rouge dans les deux).
- Handball, `v3d18f815…` : très probablement le même match que `hand_3f07`, du test final (n° 54 et 21 en rouge, 24 en blanc).

Les arbitres, les remplaçants et le public ne sont pas annotés. Les joueurs trop cachés pour être suivis à l'œil ne le sont pas non plus.
