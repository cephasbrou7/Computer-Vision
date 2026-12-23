"""Mesure du suivi d'un joueur contre des annotations au format MOT."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .arbitre import memes_pistes
from .cible import Position, designer, trajectoire
from .geometrie import iou

IOU_MINIMUM = 0.5


@dataclass
class Resultat:
    joueur: int
    images: int       # images où le joueur annoté est présent
    correctes: int    # images où il est bien suivi
    transferts: int   # passages du suivi vers un autre joueur
    images_avant_sortie: int = 0     # images avant sa première sortie du champ
    correctes_avant_sortie: int = 0
    erreur: str = ""  # raison pour laquelle le clic n'a rien donné

    @property
    def part_correcte(self) -> float:
        return self.correctes / self.images if self.images else 0.0

    @property
    def part_avant_sortie(self) -> float:
        return self.correctes_avant_sortie / self.images_avant_sortie if self.images_avant_sortie else 0.0


def lire_annotations(chemin: Path) -> np.ndarray:
    """Renvoie (n, 6) : image à partir de 0, x1, y1, x2, y2, joueur."""
    brut = np.loadtxt(chemin, delimiter=",", ndmin=2)
    image, joueur, x, y, largeur, hauteur = brut[:, :6].T
    return np.stack([image - 1, x, y, x + largeur, y + hauteur, joueur], axis=1)


def mesurer(positions: list[Position], annotations: np.ndarray, joueur: int) -> Resultat:
    correctes = correctes_avant_sortie = transferts = 0
    precedent = joueur
    fin, images_avant_sortie = _premiere_sortie(annotations, joueur)
    for position in positions:
        if position.boite is None:
            continue
        presents = annotations[annotations[:, 0] == position.image]
        if len(presents) == 0:
            continue
        scores = iou(np.array(position.boite), presents[:, 1:5])
        # Si deux joueurs se chevauchent, le bon l'emporte dès que son IoU suffit.
        bon = scores[presents[:, 5] == joueur]
        if len(bon) and bon[0] >= IOU_MINIMUM:
            correctes += 1
            correctes_avant_sortie += position.image <= fin
            precedent = joueur
        elif scores.max() >= IOU_MINIMUM:
            suivi = int(presents[scores.argmax(), 5])
            transferts += suivi != precedent
            precedent = suivi
    return Resultat(joueur, int((annotations[:, 5] == joueur).sum()), correctes, transferts,
                    images_avant_sortie, correctes_avant_sortie)


def _premiere_sortie(annotations: np.ndarray, joueur: int) -> tuple[int, int]:
    """Dernière image avant la première absence du joueur, et nombre d'images jusque-là."""
    images = np.sort(annotations[annotations[:, 5] == joueur, 0]).astype(int)
    trous = np.flatnonzero(np.diff(images) > 1)
    nombre = int(trous[0]) + 1 if len(trous) else len(images)
    return int(images[nombre - 1]), nombre


def pistes_designees(pistes: np.ndarray, annotations: np.ndarray) -> list[int]:
    """Pistes obtenues en cliquant sur chaque joueur visible sur la première image."""
    trouvees = []
    for ligne in annotations[annotations[:, 0] == 0]:
        try:
            trouvees.append(designer(pistes, 0, _centre(ligne)))
        except ValueError:  # joueur non détecté : evaluer_tous le signale
            continue
    return trouvees


def _centre(ligne: np.ndarray) -> tuple[float, float]:
    return (ligne[1] + ligne[3]) / 2, (ligne[2] + ligne[4]) / 2


def evaluer_tous(pistes: np.ndarray, identites: dict[int, int], annotations: np.ndarray,
                 nb_images: int, trou_max: int, cadre: tuple[int, int]) -> list[Resultat]:
    """Simule un clic au centre de chaque joueur visible sur la première image."""
    resultats = []
    for ligne in annotations[annotations[:, 0] == 0]:
        joueur = int(ligne[5])
        try:
            du_joueur = memes_pistes(identites, designer(pistes, 0, _centre(ligne)))
            positions = trajectoire(pistes, du_joueur, nb_images, trou_max, cadre)
            resultats.append(mesurer(positions, annotations, joueur))
        except ValueError as erreur:
            total = int((annotations[:, 5] == joueur).sum())
            avant_sortie = _premiere_sortie(annotations, joueur)[1]
            resultats.append(Resultat(joueur, total, 0, 0, avant_sortie, 0, str(erreur)))
    return resultats
