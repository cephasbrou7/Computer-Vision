"""Modules 1 et 4 : désignation du joueur, puis état du joueur à chaque image.

Cette première version fait confiance au numéro de piste donné par le suivi.
L'arbitre d'identité (étape 2) remplacera `trajectoire` sans changer le format
de sortie : il ajoutera les états DOUTE et REACQUIS.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

import numpy as np

TOLERANCE = 0.5  # distance acceptée entre le clic et le joueur, en hauteurs de joueur
DELAI = 5  # une piste n'est confirmée qu'après quelques images : on la cherche jusque-là


class Etat(str, Enum):
    SUIVI = "SUIVI"    # le joueur est vu
    MASQUE = "MASQUE"  # il disparaît brièvement, puis sa piste reprend : boîte interpolée
    PERDU = "PERDU"    # aucune position fiable


@dataclass
class Position:
    image: int
    etat: Etat
    piste: int | None = None
    boite: tuple[float, float, float, float] | None = None
    confiance: float | None = None


def designer(pistes: np.ndarray, image: int, point: tuple[float, float]) -> int:
    """Renvoie le numéro de la piste désignée par un clic sur une image."""
    for numero in range(image, image + DELAI + 1):
        piste = _piste_proche(pistes[pistes[:, 0] == numero], point)
        if piste is not None:
            return piste
    raise ValueError(f"Aucun joueur près du point ({point[0]:g}, {point[1]:g}) sur l'image {image}")


def _piste_proche(presentes: np.ndarray, point: tuple[float, float]) -> int | None:
    if len(presentes) == 0:
        return None
    x, y = point
    x1, y1, x2, y2 = presentes[:, 1:5].T
    ecart = np.hypot(np.maximum(np.maximum(x1 - x, x - x2), 0), np.maximum(np.maximum(y1 - y, y - y2), 0))
    au_centre = np.hypot((x1 + x2) / 2 - x, (y1 + y2) / 2 - y)
    choix = np.lexsort((au_centre, ecart))[0]  # boîte la plus proche, puis centre le plus proche
    if ecart[choix] > TOLERANCE * (y2 - y1)[choix]:
        return None
    return int(presentes[choix, 6])


def trajectoire(pistes: np.ndarray, piste: int, nb_images: int) -> list[Position]:
    """Donne une position par image pour la piste choisie."""
    lignes = pistes[pistes[:, 6] == piste]
    vues = {int(ligne[0]): ligne for ligne in lignes}
    if not vues:
        raise ValueError(f"Piste inconnue : {piste}")
    reperes = np.array(sorted(vues))
    boites = np.array([vues[i][1:5] for i in reperes])

    positions = []
    for image in range(nb_images):
        if image in vues:
            ligne = vues[image]
            positions.append(Position(image, Etat.SUIVI, piste, tuple(map(float, ligne[1:5])), float(ligne[5])))
        elif reperes[0] < image < reperes[-1]:
            boite = tuple(float(np.interp(image, reperes, boites[:, c])) for c in range(4))
            positions.append(Position(image, Etat.MASQUE, piste, boite))
        else:
            positions.append(Position(image, Etat.PERDU))
    return positions
