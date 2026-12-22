"""Module 4a : empreintes d'apparence, pour comparer des pistes entre elles.

OSNet transforme l'image d'un joueur en un vecteur ; deux vues du même joueur
donnent des vecteurs proches. Quelques vues bien choisies par piste suffisent,
ce qui garde un temps de calcul raisonnable.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import supervision as sv

from . import video
from .geometrie import iou

ENCODEUR = "osnet_x1_0_sportsmot"  # entraîné sur du football, du basketball et du volleyball
VUES_PAR_PISTE = 8
LONGUEUR_MINIMALE = 5  # images ; une piste plus courte ne donne pas d'empreinte fiable


def empreintes(chemin_video: Path, pistes: np.ndarray, cache: Path) -> dict[int, np.ndarray]:
    """Renvoie, pour chaque piste, une matrice (vues, dimension) de vecteurs normés.

    Les vues sont dans l'ordre du temps.
    """
    vues = choisir_vues(pistes)
    cle = hashlib.sha256(ENCODEUR.encode() + vues.tobytes()).hexdigest()
    vecteurs = _lire_cache(cache, cle)
    if vecteurs is None:
        vecteurs = _encoder(chemin_video, vues)
        cache.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(cache, cle=cle, vecteurs=vecteurs)
    return {int(piste): vecteurs[vues[:, 6] == piste] for piste in np.unique(vues[:, 6])}


def choisir_vues(pistes: np.ndarray) -> np.ndarray:
    """Choisit des vues réparties dans le temps, où le joueur est dégagé et net."""
    chevauchement = np.zeros(len(pistes))
    for image in np.unique(pistes[:, 0]):
        lignes = np.flatnonzero(pistes[:, 0] == image)
        for ligne in lignes:
            autres = lignes[lignes != ligne]
            if len(autres):
                chevauchement[ligne] = iou(pistes[ligne, 1:5], pistes[autres, 1:5]).max()
    qualite = pistes[:, 5] - 2 * chevauchement

    choisies = []
    for piste in np.unique(pistes[:, 6]):
        lignes = np.flatnonzero(pistes[:, 6] == piste)
        if len(lignes) < LONGUEUR_MINIMALE:
            continue
        for segment in np.array_split(lignes, min(VUES_PAR_PISTE, len(lignes))):
            choisies.append(segment[qualite[segment].argmax()])
    return pistes[np.sort(np.array(choisies, dtype=int))]


def _encoder(chemin_video: Path, vues: np.ndarray) -> np.ndarray:
    from reid import ReIDModel  # import tardif : lourd, et inutile quand le cache suffit

    modele = ReIDModel.from_pretrained(ENCODEUR)
    morceaux = []
    for numero, image in enumerate(video.lire(chemin_video)):
        du_moment = vues[vues[:, 0] == numero]
        if len(du_moment):
            morceaux.append(modele.extract_embeddings(sv.Detections(xyxy=du_moment[:, 1:5]), image))
    vecteurs = np.concatenate(morceaux)
    return vecteurs / np.linalg.norm(vecteurs, axis=1, keepdims=True)


def _lire_cache(cache: Path, cle: str) -> np.ndarray | None:
    if not cache.is_file():
        return None
    with np.load(cache) as contenu:
        return contenu["vecteurs"] if str(contenu["cle"]) == cle else None
