"""Module 4d : deux suivis du même joueur se relaient.

Deux détecteurs ne perdent pas le joueur aux mêmes moments. Quand le premier suivi le perd,
le second prend la suite, à condition qu'ils aient désigné le même joueur juste avant.
"""

from __future__ import annotations

from collections import deque

import numpy as np

from .cible import Position
from .geometrie import iou

MEMOIRE = 15    # dernières images où les deux suivis donnent une position
ACCORD = 0.5    # part de ces images où ils doivent montrer le même joueur
MEME_BOITE = 0.5  # IoU à partir duquel ils montrent le même joueur


def relayer(principal: list[Position], secours: list[Position], clic: int) -> tuple[list[Position], np.ndarray]:
    """Renvoie une position par image, et le suivi utilisé à chaque image (0 : principal, 1 : secours).

    On part de l'image du clic, vers la fin puis vers le début de la vidéo. Le suivi actif garde la main tant qu'il
    voit le joueur, même si l'autre n'est pas d'accord.
    """
    suivis = (principal, secours)
    resultat, choix = list(principal), np.zeros(len(principal), dtype=int)
    depart = int(principal[clic].boite is None and secours[clic].boite is not None)
    for images in (range(clic, len(principal)), range(clic, -1, -1)):
        actif, accords = depart, deque(maxlen=MEMOIRE)
        for image in images:
            if (suivis[actif][image].boite is None and suivis[1 - actif][image].boite is not None
                    and accords and np.mean(accords) >= ACCORD):
                actif = 1 - actif
            boites = [suivi[image].boite for suivi in suivis]
            if None not in boites:
                accords.append(iou(np.array(boites[0]), np.array(boites[1:]))[0] >= MEME_BOITE)
            resultat[image], choix[image] = suivis[actif][image], actif
    return resultat, choix
