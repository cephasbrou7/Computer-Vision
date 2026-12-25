# Test final sur des matchs jamais ouverts

Écrit le 25 décembre 2026, avant toute mesure. Le programme est figé au moment où ce fichier est enregistré dans Git.

## Pourquoi

Le banc de mesure a servi plusieurs fois à accepter ou à refuser un changement. Son score peut donc être un peu trop favorable. Ce test répond à deux questions :

1. Le programme marche-t-il aussi bien sur des matchs qu'il n'a jamais vus ?
2. Nos réglages différents selon le sport aident-ils vraiment ?

## Les passages

Douze passages de douze matchs, trois par sport. Aucun de ces matchs n'a servi à régler, à contrôler ou à entraîner.

- **Football et basketball** : partie « test » de SportsMOT. Les matchs déjà présents dans le banc sont retirés, puis un tirage au sort (graine 20261225) donne l'ordre des matchs et la séquence de chaque match. On prend les trois premiers matchs et les 500 premières images.
- **Handball** : `scampion/handball_video_sequences`, tirage au sort avec la même graine. On prend les trois premières séquences d'au moins 350 images, de matchs différents, en écartant tout match qui ressemble à un match déjà vu (même salle et mêmes maillots).
- **Rugby** : Wikimedia Commons, matchs d'autres tournois que celui de Montevideo déjà utilisé, tirage au sort avec la même graine. On prend les trois premiers matchs dont la vidéo montre du jeu, avec au moins cinq joueurs sur la première image et sans changement de plan, et leurs 500 premières images. Si la vidéo d'un match ne convient pas, on passe à la suivante.

Un passage n'est jamais remplacé à cause de son score.

## Les réponses attendues

Aucun de ces passages n'a d'annotations publiques. Elles sont faites à la main par Claude, à partir des boîtes du détecteur, avant de lancer le suivi. Les images où la position d'un joueur n'est pas sûre sont marquées « inconnues » et ne comptent pas. Le détecteur sert aux deux : le score est donc un peu optimiste, comme pour le handball, le basketball et le rugby du banc.

Un joueur dont la position est connue sur moins de 50 images est retiré : son score ne voudrait rien dire. (Règle ajoutée pendant les annotations, avant toute mesure.)

## Les versions comparées

- **Figée** : le programme tel quel, avec les réglages de chaque sport.
- **Réglages communs** : le même programme avec les réglages du basketball pour les quatre sports, sans aucune option propre à un sport. Au basketball et au rugby, les deux versions sont identiques : la comparaison porte donc sur le football et le handball.
- **Suivi seul** : BoT-SORT avec les réglages communs, sans arbitre, sans contour et sans lecture des numéros. Elle montre ce qu'apporte notre architecture.

## La mesure

Même règle que le banc : un clic au centre de chaque joueur annoté sur la première image, sans donner son numéro ni aucun rappel. « Juste » et « ailleurs » sont moyennés par passage, puis par sport, puis entre les sports. Nous donnons aussi l'intervalle à 95 % de la moyenne, par tirage des joueurs dans chaque passage.

Chaque version est mesurée une seule fois. Une mesure n'est relancée que si le calcul a planté.

## Ce que nous ferons du résultat

- Le score est publié dans le rapport, qu'il soit bon ou mauvais, à côté de celui du banc.
- Aucun réglage n'est modifié ensuite pour l'améliorer.
- Si les réglages communs font mieux de plus d'un point dans un sport, sans montrer plus souvent un autre endroit, nous le disons clairement et nous proposons de revenir à la version simple pour ce sport.
- Avec trois matchs par sport, un écart de quelques points peut venir du hasard. Nous ne conclurons pas sur de petits écarts.

Le détail des passages est dans `passages.yaml`, la mesure dans `mesurer.py`, les annotations dans `annotations/`. Celles du rugby sont ajoutées avant sa mesure.
