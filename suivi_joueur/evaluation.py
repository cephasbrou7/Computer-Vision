"""Mesure du suivi d'un joueur contre des annotations au format MOT."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .arbitre import memes_pistes
from .cible import Etat, Position, designer, trajectoire
from .clic import Clic
from .geometrie import iou

IOU_MINIMUM = 0.5
IOU_AILLEURS = 0.1  # en dessous, la boîte suivie n'est pas sur le joueur
MARGE = 10          # images ; juste avant ou après une absence annotée, on ne compte pas d'erreur


@dataclass
class Resultat:
    joueur: int
    images: int       # images où le joueur annoté est présent
    correctes: int    # images où il est bien suivi
    transferts: int   # passages du suivi vers un autre joueur
    images_avant_sortie: int = 0     # images avant sa première sortie du champ
    correctes_avant_sortie: int = 0
    ailleurs: int = 0  # images où le suivi montre un autre endroit que le joueur
    erreur: str = ""  # raison pour laquelle le clic n'a rien donné

    @property
    def part_correcte(self) -> float:
        return self.correctes / self.images if self.images else 0.0

    @property
    def part_avant_sortie(self) -> float:
        return self.correctes_avant_sortie / self.images_avant_sortie if self.images_avant_sortie else 0.0


def lire_annotations(chemin: Path) -> np.ndarray:
    """Renvoie (n, 6) : image à partir de 0, x1, y1, x2, y2, joueur.

    Une boîte vide (0,0,0,0) dit qu'on ne sait pas où est le joueur : ces images ne comptent ni pour ni contre le suivi.
    """
    brut = np.loadtxt(chemin, delimiter=",", ndmin=2)
    image, joueur, x, y, largeur, hauteur = brut[:, :6].T
    return np.stack([image - 1, x, y, x + largeur, y + hauteur, joueur], axis=1)


def _connues(annotations: np.ndarray) -> np.ndarray:
    return annotations[annotations[:, 3] > annotations[:, 1]]


def mesurer(positions: list[Position], annotations: np.ndarray, joueur: int) -> Resultat:
    ailleurs = _ailleurs(positions, annotations, joueur)
    annotations = _connues(annotations)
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
                    images_avant_sortie, correctes_avant_sortie, ailleurs)


def _ailleurs(positions: list[Position], annotations: np.ndarray, joueur: int) -> int:
    """Compte les images où une position est donnée alors que le joueur n'y est pas.

    Contrairement aux transferts, ce compte marche aussi quand tout le monde n'est pas annoté.
    """
    du_joueur = {int(ligne[0]): ligne[1:5] for ligne in annotations[annotations[:, 5] == joueur]}
    presences = np.array(sorted(du_joueur))
    total = 0
    for position in positions:
        if position.boite is None:
            continue
        if position.image in du_joueur:
            boite = du_joueur[position.image]
            total += boite[2] > boite[0] and iou(np.array(position.boite), boite[None])[0] < IOU_AILLEURS
        else:
            total += np.abs(presences - position.image).min() > MARGE
    return int(total)


def _premiere_sortie(annotations: np.ndarray, joueur: int) -> tuple[int, int]:
    """Dernière image avant la première absence du joueur, et nombre d'images jusque-là."""
    images = np.sort(annotations[annotations[:, 5] == joueur, 0]).astype(int)
    trous = np.flatnonzero(np.diff(images) > 1)
    nombre = int(trous[0]) + 1 if len(trous) else len(images)
    return int(images[nombre - 1]), nombre


def clics(annotations: np.ndarray) -> dict[int, Clic]:
    """Clic simulé au centre de chaque joueur visible sur la première image."""
    connues = _connues(annotations)
    return {int(ligne[5]): (0, _centre(ligne)) for ligne in connues[connues[:, 0] == 0]}


def pistes_designees(pistes: np.ndarray, clics: dict[int, Clic]) -> list[int]:
    """Pistes obtenues par ces clics."""
    trouvees = []
    for point in clics.values():
        try:
            trouvees.append(designer(pistes, *point))
        except ValueError:  # joueur non détecté : evaluer_tous le signale
            continue
    return trouvees


def _centre(ligne: np.ndarray) -> tuple[float, float]:
    return (ligne[1] + ligne[3]) / 2, (ligne[2] + ligne[4]) / 2


def evaluer_tous(pistes: np.ndarray, identites: dict[int, int], annotations: np.ndarray,
                 nb_images: int, trou_max: int, cadre: tuple[int, int],
                 points: dict[int, Clic] | None = None,
                 coupures: tuple[int, ...] = ()) -> list[Resultat]:
    """Mesure le suivi obtenu par chaque clic. Par défaut, un clic sur chaque joueur visible sur la première image."""
    resultats, connues = [], _connues(annotations)
    for joueur, point in (clics(annotations) if points is None else points).items():
        try:
            du_joueur = memes_pistes(identites, designer(pistes, *point))
            positions = trajectoire(pistes, du_joueur, nb_images, trou_max, cadre, coupures)
            resultats.append(mesurer(positions, annotations, joueur))
        except ValueError as erreur:
            total = int((connues[:, 5] == joueur).sum())
            avant_sortie = _premiere_sortie(connues, joueur)[1]
            resultats.append(Resultat(joueur, total, 0, 0, avant_sortie, 0, erreur=str(erreur)))
    return resultats


def positions(pistes: np.ndarray, identites: dict[int, int], points: dict[int, Clic], nb_images: int, trou_max: int,
              cadre: tuple[int, int], coupures: tuple[int, ...] = ()) -> dict[int, list[Position]]:
    """Position à chaque image du joueur désigné par chaque clic. Il est perdu partout si le clic ne donne rien."""
    trouvees = {}
    for joueur, point in points.items():
        try:
            trouvees[joueur] = trajectoire(
                pistes, memes_pistes(identites, designer(pistes, *point)), nb_images, trou_max, cadre, coupures)
        except ValueError:
            trouvees[joueur] = [Position(image, Etat.PERDU) for image in range(nb_images)]
    return trouvees
