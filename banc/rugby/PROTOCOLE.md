# Rugby : corriger, puis mesurer une seule fois

Écrit le 26 décembre 2026, avant d'avoir ouvert les vidéos de mesure. Un premier essai avait déjà eu lieu sur un extrait de réglage de Montevideo : tenir compte du trajet (`arbitre.trajet`, valeurs 0,05 et 0,1) et abaisser `ressemblance` (0,75 et 0,70). Il compte comme la première des quatre corrections.

Le [test final](../test_final/RESULTAT.md) donne 47,2 % au rugby, contre 82 % dans les autres sports. Nous rouvrons donc les réglages du rugby, et seulement eux. Le football, le handball et le basketball ne changent pas.

## Les vidéos

Toutes viennent de Wikimedia Commons, sous licence libre. Les trois matchs de rugby du test final ne servent ni à régler ni à choisir.

- **Réglage** : Montevideo 2024 (hommes samedi V2 et V3, hommes dimanche V1, femmes samedi V2), Punta del Este 2019 (n° 20 et 21), Uruguay-Canada 2018 (vidéo 1), Espagne-Chine 2016.
- **Mesure** : Uruguay-Chili 2023 (vidéo 3), Uruguay-Argentine XV 2016, Punta del Este 2017 (Argentine-Fidji vidéo 1 et Uruguay-Canada vidéo 1).

Les vidéos de mesure ont été choisies sur une seule vignette, pour vérifier qu'elles montrent du jeu. Elles ne sont ouvertes qu'une fois la nouvelle version figée dans Git. Aucun match de mesure ne vient de la même édition d'un tournoi qu'une vidéo de réglage ; Punta del Este apparaît des deux côtés, en 2017 et en 2019.

## Les essais

- Au plus **quatre corrections** sont essayées sur les vidéos de réglage. Chacune est notée, qu'elle marche ou non.
- Une correction est gardée si le score moyen des extraits de réglage monte et si les images « ailleurs » n'augmentent pas de plus d'un point.

## La mesure

- Dans chaque vidéo : les 500 premières images à partir de la première qui montre au moins cinq joueurs, sans changement de plan. Une vidéo où c'est impossible est écartée et signalée. Un passage n'est jamais écarté à cause de son score.
- Les annotations sont faites avant de lancer le suivi, avec les règles du test final : un clic au centre de chaque joueur visible à la première image, sans numéro ni rappel. Un joueur connu sur moins de 50 images est retiré.
- La version actuelle et la nouvelle sont mesurées une fois chacune.

## La décision

La nouvelle version est adoptée si, en moyenne sur les passages de mesure, « juste » monte d'au moins 2 points et si « ailleurs » n'augmente pas de plus d'un point. Sinon, la version actuelle reste. Le résultat est publié dans les deux cas.
