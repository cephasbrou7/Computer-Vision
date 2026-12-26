"""Vérifie avec le contour quel joueur l'utilisateur a désigné.

Quand un joueur est à moitié caché, le détecteur ne le voit pas toujours à l'image du clic. Le point tombe alors dans
la boîte d'un voisin, et le programme suivrait ce voisin. SAM 2.1 part du point lui-même : on suit ce contour un court
moment, puis on regarde dans quelle piste il se trouve.
"""

from __future__ import annotations

import itertools
from pathlib import Path

import numpy as np

from . import cible, plans, video

DUREE_S = 2.0       # temps pendant lequel le contour est suivi
IMAGES_MINIMUM = 5  # images communes entre le contour et une piste pour se prononcer
DEDANS = 0.8        # part du contour dans une piste pour dire que c'est le joueur
DEHORS = 0.5        # en dessous, le contour contredit la piste sous le clic
RAYON = 2.5         # demi-côté de la zone regardée, en hauteurs de joueur
VOISINES = 5        # boîtes proches du clic qui donnent la hauteur d'un joueur

Clic = tuple[int, tuple[float, float]]  # numéro d'image, point


def preciser(chemin_video: Path, pistes: np.ndarray, clic: Clic, contoureur) -> Clic:
    """Renvoie le même clic, ou un clic équivalent sur la bonne piste si le contour contredit celle du premier."""
    image, point = clic
    ips, cadre = video.infos(chemin_video).ips, video.infos(chemin_video).cadre
    fin = min([image + round(DUREE_S * ips), *(c for c in plans.coupures(chemin_video) if c > image)])
    images = list(itertools.islice(video.lire(chemin_video), image, fin))
    contours = contoureur.suivre_point(images, point, round(RAYON * _hauteur(pistes, image, point, cadre)))
    return choisir(pistes, clic, contours)


def choisir(pistes: np.ndarray, clic: Clic, contours: list[tuple[np.ndarray, np.ndarray]]) -> Clic:
    """`contours` donne, à partir de l'image du clic, un masque et le coin (x, y) de sa zone dans l'image."""
    image, point = clic
    parts: dict[int, dict[int, float]] = {}  # piste -> image -> part du contour dans la boîte
    for numero, (masque, coin) in enumerate(contours, image):
        total = masque.sum()
        if not total:
            continue
        for ligne in pistes[pistes[:, 0] == numero]:
            x1, y1, x2, y2 = np.clip(np.round(ligne[1:5] - np.tile(coin, 2)), 0, np.tile(masque.shape[::-1], 2)).astype(int)
            parts.setdefault(int(ligne[6]), {})[numero] = masque[y1:y2, x1:x2].sum() / total
    moyennes = {piste: np.mean(list(valeurs.values())) for piste, valeurs in parts.items() if len(valeurs) >= IMAGES_MINIMUM}
    if not moyennes:
        return clic
    try:
        designee = cible.designer(pistes, image, point)
    except ValueError:
        designee = None
    meilleure = max(moyennes, key=moyennes.get)
    if meilleure == designee or moyennes[meilleure] < DEDANS or moyennes.get(designee, 0.0) >= DEHORS:
        return clic
    for numero, part in sorted(parts[meilleure].items()):
        x1, y1, x2, y2 = pistes[(pistes[:, 0] == numero) & (pistes[:, 6] == meilleure)][0, 1:5]
        nouveau = numero, (float((x1 + x2) / 2), float((y1 + y2) / 2))
        if part >= DEDANS and cible.designer(pistes, *nouveau) == meilleure:
            return nouveau
    return clic


def _hauteur(pistes: np.ndarray, image: int, point: tuple[float, float], cadre: tuple[int, int]) -> float:
    """Hauteur d'un joueur près du clic. Plus un joueur est loin, plus il est haut dans l'image : l'écart vertical compte plus."""
    presentes = pistes[pistes[:, 0] == image]
    if not len(presentes):
        return cadre[1] / 8
    x1, y1, x2, y2 = presentes[:, 1:5].T
    ecarts = np.abs((y1 + y2) / 2 - point[1]) + 0.3 * np.abs((x1 + x2) / 2 - point[0])
    return float(np.median((y2 - y1)[np.argsort(ecarts)[:VOISINES]]))
