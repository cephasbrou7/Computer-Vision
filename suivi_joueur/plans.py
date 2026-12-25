"""Changements de plan : la caméra change d'un coup, ou un ralenti commence.

Rien ne prouve que le joueur au même endroit après la coupure est le même. Le suivi repart donc de zéro à chaque plan,
et l'arbitre ne réunit deux pistes de plans différents que si elles portent le même numéro dans la même équipe.

Une coupure se reconnaît en deux temps. D'abord, l'image change bien plus qu'aux images voisines. Ensuite, on ne
retrouve pas le décor d'une image dans l'autre : c'est ce qui la distingue d'un flash ou d'un mouvement brusque.
Les fondus et les volets animés ne sont pas reconnus.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

from . import video

MINIATURE = (64, 36)
CHANGEMENT = 6.0       # écart moyen entre deux miniatures, sur 255
RAPPORT = 3.0          # ... et par rapport aux images voisines
VOISINES = 5           # images regardées de chaque côté
LARGEUR_DECOR = 640
DECOR_COMMUN = 0.4     # part des points du décor à retrouver pour que ce soit le même plan
POINTS_MINIMUM = 10


def coupures(chemin_video: Path) -> tuple[int, ...]:
    """Numéro de la première image de chaque plan, sauf le premier."""
    etat = Path(chemin_video).stat()
    return _chercher(str(chemin_video), etat.st_size, etat.st_mtime_ns)


def plan(image: float | np.ndarray, coupures: tuple[int, ...]) -> np.ndarray:
    """Rang du plan qui contient cette image."""
    return np.searchsorted(coupures, image, side="right")


@lru_cache(maxsize=32)
def _chercher(chemin: str, _taille: int, _date: int) -> tuple[int, ...]:
    miniatures = np.array([cv2.resize(image, MINIATURE, interpolation=cv2.INTER_AREA) for image in video.lire(Path(chemin))])
    if len(miniatures) < 2:
        return ()
    suspectes = brusques(miniatures)
    if not suspectes:
        return ()
    voulues = {numero for suspecte in suspectes for numero in (suspecte - 1, suspecte)}
    images = {numero: image for numero, image in enumerate(video.lire(Path(chemin))) if numero in voulues}
    return tuple(numero for numero in suspectes if not meme_decor(images[numero - 1], images[numero]))


def brusques(miniatures: np.ndarray) -> list[int]:
    """Images très différentes de la précédente, alors que leurs voisines changent peu."""
    ecarts = np.array([cv2.norm(a, b, cv2.NORM_L1) / a.size for a, b in zip(miniatures, miniatures[1:])])
    trouvees = []
    for rang in np.flatnonzero(ecarts >= CHANGEMENT):
        autour = np.concatenate([ecarts[max(0, rang - VOISINES):rang], ecarts[rang + 1:rang + 1 + VOISINES]])
        if len(autour) and ecarts[rang] >= RAPPORT * max(float(np.median(autour)), 1.0):
            trouvees.append(int(rang) + 1)
    return trouvees


def meme_decor(avant: np.ndarray, apres: np.ndarray) -> bool:
    """Vrai si un simple mouvement de caméra explique le passage d'une image à l'autre."""
    reperes = cv2.ORB_create(1500)
    contraste = cv2.createCLAHE(3, (8, 8))
    points, signatures = [], []
    for image in (avant, apres):
        echelle = LARGEUR_DECOR / image.shape[1]
        reduite = cv2.resize(image, None, fx=echelle, fy=echelle, interpolation=cv2.INTER_AREA)
        trouves, signature = reperes.detectAndCompute(contraste.apply(cv2.cvtColor(reduite, cv2.COLOR_BGR2GRAY)), None)
        points.append(trouves)
        signatures.append(signature)
    if any(signature is None for signature in signatures):
        return False
    paires = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True).match(*signatures)
    if len(paires) < POINTS_MINIMUM:
        return False
    depart = np.float32([points[0][paire.queryIdx].pt for paire in paires])
    arrivee = np.float32([points[1][paire.trainIdx].pt for paire in paires])
    _, fiables = cv2.estimateAffinePartial2D(depart, arrivee, ransacReprojThreshold=3)
    return fiables is not None and fiables.sum() >= max(POINTS_MINIMUM, DECOR_COMMUN * len(paires))
