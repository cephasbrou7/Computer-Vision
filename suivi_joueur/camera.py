"""Mouvement de la caméra, pour savoir si un joueur a pu aller d'un endroit à un autre.

Entre deux images, le décor (tout sauf les joueurs) se déplace d'un bloc. En ajoutant ces déplacements,
on peut replacer un joueur vu il y a deux secondes dans l'image d'aujourd'hui, même si la caméra a tourné.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import cv2
import numpy as np

from . import plans, video

REDUCTION = 0.5       # le mouvement est cherché sur une image réduite, plus rapide
REPERES_MINIMUM = 12  # points du décor nécessaires pour croire le mouvement trouvé
MARGE = 1.0           # déplacement toujours permis, en hauteurs de joueur
VITESSE_MAX = 3.0     # en hauteurs de joueur par seconde ; au-delà, ce n'est pas le même joueur
VITESSE_COURANTE = 1.5


def mouvements(chemin_video: Path, pistes: np.ndarray, cache: Path) -> np.ndarray:
    """Matrices (images, 3, 3) : passage de la première image à chaque image. NaN si le mouvement est introuvable.

    Après un changement de plan, les matrices repartent de la première image du nouveau plan.
    """
    cle = hashlib.sha256(repr((REDUCTION, REPERES_MINIMUM)).encode() + pistes[:, :5].tobytes()).hexdigest()
    if cache.is_file():
        with np.load(cache) as contenu:
            if str(contenu["cle"]) == cle:
                return contenu["matrices"]
    matrices, precedente = [], None
    coupures = plans.coupures(chemin_video)
    for numero, image in enumerate(video.lire(chemin_video)):
        grise = cv2.cvtColor(cv2.resize(image, None, fx=REDUCTION, fy=REDUCTION, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
        if precedente is None or numero in coupures:
            matrices.append(np.eye(3))
        else:
            matrices.append(_entre(precedente, grise, pistes[pistes[:, 0] == numero - 1, 1:5] * REDUCTION) @ matrices[-1])
        precedente = grise
    resultat = np.array(matrices)
    cache.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(cache, cle=cle, matrices=resultat)
    return resultat


def _entre(avant: np.ndarray, apres: np.ndarray, joueurs: np.ndarray) -> np.ndarray:
    decor = np.full(avant.shape, 255, np.uint8)
    for x1, y1, x2, y2 in joueurs.clip(0).astype(int):
        decor[y1:y2, x1:x2] = 0
    points = cv2.goodFeaturesToTrack(avant, 400, 0.01, 8, mask=decor)
    if points is None:
        return np.full((3, 3), np.nan)
    suivis, trouves, _ = cv2.calcOpticalFlowPyrLK(avant, apres, points, None)
    trouves = trouves[:, 0] == 1
    if trouves.sum() < REPERES_MINIMUM:
        return np.full((3, 3), np.nan)
    affine, fiables = cv2.estimateAffinePartial2D(points[trouves], suivis[trouves], ransacReprojThreshold=2)
    if affine is None or fiables.sum() < REPERES_MINIMUM:
        return np.full((3, 3), np.nan)
    matrice = np.eye(3)
    matrice[:2] = affine
    matrice[:2, 2] /= REDUCTION
    return matrice


def vraisemblance(
    pistes: np.ndarray, matrices: np.ndarray, ips: float, coupures: tuple[int, ...] = (),
) -> dict[tuple[int, int], float]:
    """Pour chaque piste a suivie d'une piste b : 1 si b reprend où a s'arrête, 0 à vitesse courante, -1 au-delà.

    -inf : trop loin pour que ce soit le même joueur. 0 quand le mouvement de la caméra est inconnu,
    par exemple entre deux plans.
    """
    numeros = np.unique(pistes[:, 6]).astype(int)
    debuts = [pistes[np.argmax(pistes[:, 6] == n)] for n in numeros]
    fins = [pistes[pistes[:, 6] == n][-1] for n in numeros]
    resultat = {}
    for a, fin in zip(numeros, fins):
        for b, debut in zip(numeros, debuts):
            if a == b:
                continue
            passage = matrices[int(debut[0])] @ np.linalg.inv(matrices[int(fin[0])]) if (
                np.isfinite(matrices[[int(debut[0]), int(fin[0])]]).all()
                and plans.plan(debut[0], coupures) == plans.plan(fin[0], coupures)) else None
            if passage is None:
                resultat[a, b] = 0.0
                continue
            attendu = passage @ np.array([(fin[1] + fin[3]) / 2, fin[4], 1.0])
            distance = np.hypot((debut[1] + debut[3]) / 2 - attendu[0], debut[4] - attendu[1]) / (debut[4] - debut[2])
            attente = max(debut[0] - fin[0], 0) / ips
            if distance > MARGE + VITESSE_MAX * attente:
                resultat[a, b] = -np.inf
            else:
                resultat[a, b] = max(1 - distance / (MARGE / 2 + VITESSE_COURANTE * attente), -1.0)
    return resultat
