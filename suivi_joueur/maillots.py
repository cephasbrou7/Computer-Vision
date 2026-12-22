"""Couleur des maillots, second avis avant de corriger un échange de numéros."""

from __future__ import annotations

import cv2
import numpy as np

from .geometrie import iou

VUES = 5  # vues les plus dégagées, avant et après l'épisode


def gain(
    images: list[np.ndarray], pistes: np.ndarray, debut: int, fin: int, marge: int, changes: dict[int, int],
) -> float:
    """Ressemblance moyenne gagnée par les corrections, entre -1 et 1. 0 si rien n'est comparable.

    `changes` associe un numéro de piste au joueur réel. Une bonne correction donne au joueur,
    après l'épisode, un maillot plus proche de celui qu'il portait avant.
    """
    avant, apres = range(debut, debut + marge + 1), range(fin - marge, fin + 1)
    gains = []
    for piste, joueur in changes.items():
        reference = _couleurs(images, pistes, debut, joueur, avant)
        corrigee = _couleurs(images, pistes, debut, piste, apres)
        actuelle = _couleurs(images, pistes, debut, joueur, apres)
        if reference is not None and corrigee is not None and actuelle is not None:
            gains.append(_ressemblance(reference, corrigee) - _ressemblance(reference, actuelle))
    return float(np.mean(gains)) if gains else 0.0


def _couleurs(images: list[np.ndarray], pistes: np.ndarray, debut: int, piste: int, numeros: range) -> np.ndarray | None:
    """Histogramme moyen du torse, sur les vues où le joueur est le plus dégagé."""
    vues = []
    for numero in numeros:
        presents = pistes[pistes[:, 0] == numero]
        lui = presents[presents[:, 6] == piste]
        if len(lui) == 0 or not 0 <= numero - debut < len(images):
            continue
        autres = presents[presents[:, 6] != piste]
        x1, y1, x2, y2 = lui[0, 1:5]
        largeur, hauteur = x2 - x1, y2 - y1
        torse = images[numero - debut][
            max(0, int(y1 + 0.15 * hauteur)):max(0, int(y1 + 0.5 * hauteur)),
            max(0, int(x1 + 0.25 * largeur)):max(0, int(x2 - 0.25 * largeur))]
        if torse.size:
            vues.append((iou(lui[0, 1:5], autres[:, 1:5]).max(initial=0.0), _histogramme(torse)))
    if not vues:
        return None
    vues.sort(key=lambda vue: vue[0])
    return np.mean([histogramme for _, histogramme in vues[:VUES]], axis=0)


def _histogramme(torse: np.ndarray) -> np.ndarray:
    teintes = cv2.cvtColor(torse, cv2.COLOR_BGR2HSV)
    histogramme = cv2.calcHist([teintes], [0, 1, 2], None, [8, 4, 4], [0, 180, 0, 256, 0, 256]).ravel()
    return histogramme / histogramme.sum()


def _ressemblance(a: np.ndarray, b: np.ndarray) -> float:
    """Coefficient de Bhattacharyya : 1 pour des couleurs identiques, 0 sans couleur commune."""
    return float(np.sqrt(a * b).sum())
