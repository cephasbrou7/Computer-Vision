"""Module 2b : suivi de tous les joueurs, pour relier les détections entre images."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import supervision as sv
from trackers import BoTSORTTracker, ByteTrackTracker

from . import video
from .config import Suivi
from .geometrie import part_commune

PART_RACCORD = 0.5  # part de la plus petite boîte contenue dans l'autre, entre la fin d'une piste et sa suite


def suivre(chemin_video: Path, detections: np.ndarray, reglages: Suivi) -> np.ndarray:
    """Renvoie un tableau (n, 7) : image, x1, y1, x2, y2, confiance, numéro de piste."""
    traqueur = _creer(reglages, video.infos(chemin_video).ips)
    lignes = []
    for numero, image in enumerate(video.lire(chemin_video)):
        du_moment = detections[detections[:, 0] == numero]
        entree = sv.Detections(
            xyxy=du_moment[:, 1:5],
            confidence=du_moment[:, 5],
            class_id=np.zeros(len(du_moment), dtype=int),
        )
        # Seul BoT-SORT utilise l'image, pour estimer le mouvement de la caméra.
        suivies = traqueur.update(entree, frame=image if reglages.methode == "botsort" else None)
        for boite, confiance, piste in zip(suivies.xyxy, suivies.confidence, suivies.tracker_id):
            if piste >= 0:  # -1 : piste pas encore confirmée
                lignes.append((numero, *boite, confiance, piste))
    return np.array(lignes, dtype=np.float64).reshape(-1, 7)


def raccorder(pistes: np.ndarray, trou_max: int, separees: set[tuple[int, int]] = frozenset()) -> np.ndarray:
    """Réunit une piste qui s'arrête et une piste qui naît peu après au même endroit.

    Cela arrive quand un joueur est à moitié caché : sa boîte change de taille et le
    suivi lui donne un nouveau numéro. Sa position suffit alors à le reconnaître,
    même s'il est vu de dos après avoir été vu de face. Les paires de `separees` ne sont
    jamais réunies : la couleur du maillot a montré que ce sont deux joueurs.
    """
    if len(pistes) == 0:
        return pistes
    numeros = np.unique(pistes[:, 6])
    premieres = np.array([pistes[np.argmax(pistes[:, 6] == n)] for n in numeros])
    dernieres = np.array([pistes[pistes[:, 6] == n][-1] for n in numeros])
    candidats = []
    for fin in dernieres:
        attente = premieres[:, 0] - fin[0]
        proches = premieres[(attente > 0) & (attente <= trou_max)]
        for debut, score in zip(proches, part_commune(fin[1:5], proches[:, 1:5])):
            if score >= PART_RACCORD and (fin[6], debut[6]) not in separees:
                candidats.append((-score, fin[6], debut[6]))

    suite_de: dict[float, float] = {}  # nouvelle piste -> piste qu'elle prolonge
    for _, ancienne, nouvelle in sorted(candidats):
        if nouvelle not in suite_de and ancienne not in suite_de.values():
            suite_de[nouvelle] = ancienne
    raccordees = pistes.copy()
    # Une suite commence toujours après la piste qu'elle prolonge : l'ordre du temps suffit.
    for nouvelle in premieres[np.argsort(premieres[:, 0]), 6]:
        if nouvelle in suite_de:
            suite_de[nouvelle] = suite_de.get(suite_de[nouvelle], suite_de[nouvelle])
            raccordees[pistes[:, 6] == nouvelle, 6] = suite_de[nouvelle]
    return raccordees


def _creer(reglages: Suivi, ips: float):
    communs = {
        "lost_track_buffer": round(reglages.memoire_s * 30),  # la bibliothèque compte à 30 images/s
        "frame_rate": ips,
        "track_activation_threshold": reglages.confiance_nouvelle,
        "high_conf_det_threshold": reglages.confiance_forte,
    }
    if reglages.methode == "botsort":
        return BoTSORTTracker(**communs)
    if reglages.methode == "bytetrack":
        return ByteTrackTracker(**communs)
    raise ValueError(f"Méthode de suivi inconnue : {reglages.methode}")
