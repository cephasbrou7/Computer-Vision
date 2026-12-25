"""Lecture et écriture de vidéos, image par image.

Tous les réglages du suivi ont été choisis sur des vidéos de 24 à 30 images par seconde. Une vidéo plus rapide
ou à rythme irrégulier est donc ramenée à ce rythme dès la lecture : les autres modules n'ont pas à s'en occuper.
"""

from __future__ import annotations

import bisect
import itertools
import json
import math
import shutil
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

IPS_MAXIMUM = 31.0  # images par seconde ; au-delà, on ne garde qu'une image sur deux, sur trois…
ECART_REGULIER = 2  # images d'avance ou de retard permises avant de juger le rythme irrégulier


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
    cadence = rythme(chemin)
    try:
        return InfosVideo(
            largeur=int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)),
            hauteur=int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            ips=cadence.ips,
        )
    finally:
        capture.release()


def lire(chemin: Path) -> Iterator[np.ndarray]:
    """Produit les images de la vidéo, au format BGR d'OpenCV, à 31 images par seconde au plus."""
    capture = _ouvrir(chemin)
    cadence = rythme(chemin)
    lue, image = -1, None
    try:
        for voulue in cadence.sources():
            while lue < voulue:
                if not capture.grab():
                    return
                lue += 1
                image = None
            if image is None:
                ok, image = capture.retrieve()
                if not ok:
                    return
                yield image
            else:  # rythme irrégulier : la même image dure plus longtemps
                yield image.copy()
    finally:
        capture.release()


@dataclass(frozen=True)
class Rythme:
    """Images du fichier à garder. `choisies` les donne une par une si le rythme du fichier est irrégulier."""

    ips: float
    pas: int = 1
    choisies: tuple[int, ...] | None = None

    @property
    def change(self) -> bool:
        return self.pas > 1 or self.choisies is not None

    def sources(self) -> Iterator[int]:
        """Numéro, dans le fichier, de chaque image lue."""
        if self.choisies is not None:
            return iter(self.choisies)
        return itertools.count(0, self.pas)

    def source(self, image: int) -> int:
        if self.choisies is not None:
            return self.choisies[min(image, len(self.choisies) - 1)]
        return image * self.pas

    def lue(self, source: int) -> int:
        """Image lue qui montre l'image `source` du fichier, ou la plus proche avant elle."""
        if self.choisies is not None:
            rang = bisect.bisect_left(self.choisies, source)
            montree = rang < len(self.choisies) and self.choisies[rang] == source
            return rang if montree else max(rang - 1, 0)
        return source // self.pas


def rythme(chemin: Path) -> Rythme:
    if not Path(chemin).is_file():
        raise FileNotFoundError(f"Vidéo introuvable : {chemin}")
    etat = Path(chemin).stat()
    return _calculer_rythme(str(chemin), etat.st_size, etat.st_mtime_ns)


@lru_cache(maxsize=32)
def _calculer_rythme(chemin: str, _taille: int, _date: int) -> Rythme:
    capture = _ouvrir(Path(chemin))
    annonce = capture.get(cv2.CAP_PROP_FPS)
    capture.release()
    return choisir_rythme(annonce, _instants(chemin))


def choisir_rythme(annonce: float, instants: np.ndarray) -> Rythme:
    """`annonce` : images par seconde d'après le fichier. `instants` : moment de chaque image, en secondes, si connu."""
    if len(instants) < 2 or instants[-1] <= instants[0]:
        ips = annonce or 25.0
        return Rythme(ips / _pas(ips), _pas(ips))
    instants = instants - instants[0]
    moyenne = (len(instants) - 1) / instants[-1]
    # Le chiffre annoncé est plus précis que la moyenne, sauf quand il est faux.
    ips = annonce if annonce and abs(annonce / moyenne - 1) < 0.02 else moyenne
    retards = instants * ips - np.arange(len(instants))
    if np.ptp(retards) <= ECART_REGULIER:
        return Rythme(ips / _pas(ips), _pas(ips))
    ips = 1 / float(np.median(np.diff(instants)))
    ips /= _pas(ips)
    voulus = np.arange(math.floor(instants[-1] * ips) + 1) / ips
    # Une image reste affichée jusqu'à la suivante ; la petite marge absorbe les arrondis du fichier.
    choisies = np.searchsorted(instants, voulus + 0.1 / ips, side="right") - 1
    return Rythme(ips, choisies=tuple(choisies.tolist()))


def _pas(ips: float) -> int:
    return max(1, math.ceil(ips / IPS_MAXIMUM))


def _instants(chemin: str) -> np.ndarray:
    """Moment d'affichage de chaque image, lu sans décoder la vidéo. Vide si ffprobe manque ou ne sait pas."""
    if shutil.which("ffprobe") is None:
        return np.empty(0)
    sortie = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts_time", "-of", "json", chemin],
        capture_output=True, text=True)
    try:
        return np.sort([float(paquet["pts_time"]) for paquet in json.loads(sortie.stdout)["packets"]])
    except (json.JSONDecodeError, KeyError, ValueError):
        return np.empty(0)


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
