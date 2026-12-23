"""Lecture et écriture de vidéos, image par image."""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np


@dataclass(frozen=True)
class InfosVideo:
    largeur: int
    hauteur: int
    ips: float  # images par seconde

    @property
    def cadre(self) -> tuple[int, int]:
        return self.largeur, self.hauteur


def infos(chemin: Path) -> InfosVideo:
    capture = _ouvrir(chemin)
    try:
        return InfosVideo(
            largeur=int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)),
            hauteur=int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            ips=capture.get(cv2.CAP_PROP_FPS) or 25.0,
        )
    finally:
        capture.release()


def lire(chemin: Path) -> Iterator[np.ndarray]:
    """Produit les images de la vidéo, au format BGR d'OpenCV."""
    capture = _ouvrir(chemin)
    try:
        while True:
            ok, image = capture.read()
            if not ok:
                return
            yield image
    finally:
        capture.release()


def _ouvrir(chemin: Path) -> cv2.VideoCapture:
    if not Path(chemin).is_file():
        raise FileNotFoundError(f"Vidéo introuvable : {chemin}")
    capture = cv2.VideoCapture(str(chemin))
    if not capture.isOpened():
        raise ValueError(f"Vidéo illisible : {chemin}")
    return capture


class Ecrivain:
    """Encode en H.264 avec ffmpeg, pour une vidéo lisible dans un navigateur."""

    def __init__(self, chemin: Path, largeur: int, hauteur: int, ips: float) -> None:
        if shutil.which("ffmpeg") is None:
            raise RuntimeError("ffmpeg est nécessaire pour écrire la vidéo")
        chemin.parent.mkdir(parents=True, exist_ok=True)
        self._processus = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error",
             "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{largeur}x{hauteur}", "-r", f"{ips}",
             "-i", "-", "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p",
             "-movflags", "+faststart", str(chemin)],
            stdin=subprocess.PIPE,
        )

    def ecrire(self, image: np.ndarray) -> None:
        self._processus.stdin.write(image.tobytes())

    def __enter__(self) -> Ecrivain:
        return self

    def __exit__(self, type_erreur, *_) -> None:
        self._processus.stdin.close()
        if self._processus.wait() != 0 and type_erreur is None:
            raise RuntimeError("ffmpeg n'a pas pu écrire la vidéo")
