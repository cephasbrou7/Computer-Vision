"""Couleur des maillots : second avis avant une correction, et alerte si une piste change d'équipe."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path

import cv2
import numpy as np

from . import video
from .geometrie import iou

Vue = tuple[float, np.ndarray]  # part cachée par un autre joueur, couleurs du torse

VUES = 5  # vues les plus dégagées, avant et après l'épisode
MEME_MAILLOT = 0.62  # ressemblance minimale entre deux joueurs de la même équipe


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
            gains.append(ressemblance(reference, corrigee) - ressemblance(reference, actuelle))
    return float(np.mean(gains)) if gains else 0.0


def relever(chemin_video: Path, pistes: np.ndarray, demandes: dict[int, set[int]]) -> dict[tuple[int, int], Vue]:
    """Lit la vidéo une fois et garde le maillot des pistes demandées, image par image."""
    vues = {}
    for numero, image in enumerate(video.lire(chemin_video)):
        for piste in demandes.get(numero, ()):
            if (vue := _vue(image, pistes[pistes[:, 0] == numero], piste)) is not None:
                vues[numero, piste] = vue
    return vues


def par_piste(chemin_video: Path, pistes: np.ndarray, vues: np.ndarray) -> dict[int, np.ndarray]:
    """Couleurs du maillot de chaque piste, relevées sur les vues choisies (mêmes colonnes que `pistes`)."""
    demandes, relevees = defaultdict(set), defaultdict(list)
    for vue in vues:
        demandes[int(vue[0])].add(int(vue[6]))
    for (_, piste), vue in relever(chemin_video, pistes, demandes).items():
        relevees[piste].append(vue)
    return {piste: moyenne(vues_piste) for piste, vues_piste in relevees.items()}


def meme_equipe(a: np.ndarray | None, b: np.ndarray | None) -> bool:
    """Faux si les deux maillots n'ont pas les mêmes couleurs. Vrai par défaut si l'un des deux n'a pas été vu."""
    return a is None or b is None or ressemblance(a, b) >= MEME_MAILLOT


def moyenne(vues: Iterable[Vue | None]) -> np.ndarray | None:
    """Couleurs moyennes sur les vues où le joueur est le plus dégagé."""
    degagees = sorted((vue for vue in vues if vue is not None), key=lambda vue: vue[0])[:VUES]
    return np.mean([couleurs for _, couleurs in degagees], axis=0) if degagees else None


def _couleurs(images: list[np.ndarray], pistes: np.ndarray, debut: int, piste: int, numeros: range) -> np.ndarray | None:
    return moyenne(
        _vue(images[numero - debut], pistes[pistes[:, 0] == numero], piste)
        for numero in numeros if 0 <= numero - debut < len(images))


def _vue(image: np.ndarray, presents: np.ndarray, piste: int) -> Vue | None:
    """Couleurs du torse d'un joueur, et part cachée par un autre."""
    lui = presents[presents[:, 6] == piste]
    if len(lui) == 0:
        return None
    x1, y1, x2, y2 = lui[0, 1:5]
    largeur, hauteur = x2 - x1, y2 - y1
    torse = image[
        max(0, int(y1 + 0.15 * hauteur)):max(0, int(y1 + 0.5 * hauteur)),
        max(0, int(x1 + 0.25 * largeur)):max(0, int(x2 - 0.25 * largeur))]
    if torse.size == 0:
        return None
    autres = presents[presents[:, 6] != piste]
    return iou(lui[0, 1:5], autres[:, 1:5]).max(initial=0.0), _histogramme(torse)


def _histogramme(torse: np.ndarray) -> np.ndarray:
    teintes = cv2.cvtColor(torse, cv2.COLOR_BGR2HSV)
    histogramme = cv2.calcHist([teintes], [0, 1, 2], None, [8, 4, 4], [0, 180, 0, 256, 0, 256]).ravel()
    return histogramme / histogramme.sum()


def ressemblance(a: np.ndarray, b: np.ndarray) -> float:
    """Coefficient de Bhattacharyya : 1 pour des couleurs identiques, 0 sans couleur commune."""
    return float(np.sqrt(a * b).sum())
