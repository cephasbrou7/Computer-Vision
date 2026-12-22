"""Module 2b : suivi de tous les joueurs, pour relier les détections entre images."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import supervision as sv
from trackers import BoTSORTTracker, ByteTrackTracker

from . import video
from .config import Suivi

SEUIL_SUR = 0.5  # au-dessus, une détection peut créer une piste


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


def _creer(reglages: Suivi, ips: float):
    communs = {
        "lost_track_buffer": round(reglages.memoire_s * 30),  # la bibliothèque compte à 30 images/s
        "frame_rate": ips,
        "track_activation_threshold": SEUIL_SUR,
        "high_conf_det_threshold": SEUIL_SUR,
    }
    if reglages.methode == "botsort":
        return BoTSORTTracker(**communs)
    if reglages.methode == "bytetrack":
        return ByteTrackTracker(**communs)
    raise ValueError(f"Méthode de suivi inconnue : {reglages.methode}")
