"""Module 5a : silhouette de la cible à chaque image, pour l'isoler du fond."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import plans, video
from .cible import Etat, Position
from .contour import Contoureur, boite_du_masque, coins_zone
from .geometrie import iou

TRANCHE = 50        # images suivies d'un seul tenant, pour limiter la mémoire
RAPPEL = 10         # images entre deux boîtes données à SAM, pour qu'il ne dérive pas
IOU_MINIMUM = 0.4   # en dessous, le contour contredit la boîte : il est ignoré


@dataclass(frozen=True)
class Silhouette:
    masque: np.ndarray  # booléen, de la taille de la zone recadrée
    coin: np.ndarray    # position (x, y) de cette zone dans l'image


def silhouettes(
    chemin_video: Path, positions: list[Position], contoureur: Contoureur,
) -> Iterator[tuple[np.ndarray, Silhouette | None]]:
    """Produit chaque image de la vidéo avec la silhouette du joueur, si elle est connue."""
    tranche: list[tuple[np.ndarray, Position]] = []
    coupures = plans.coupures(chemin_video)
    for image, position in zip(video.lire(chemin_video), positions):
        if tranche and (position.boite is None or len(tranche) == TRANCHE or position.image in coupures):
            yield from _traiter(tranche, contoureur)
            tranche = []
        if position.boite is None:
            yield image, None
        else:
            tranche.append((image, position))
    if tranche:
        yield from _traiter(tranche, contoureur)


def _traiter(
    tranche: list[tuple[np.ndarray, Position]], contoureur: Contoureur,
) -> Iterator[tuple[np.ndarray, Silhouette | None]]:
    boites = np.array([position.boite for _, position in tranche])
    centres = (boites[:, :2] + boites[:, 2:]) / 2
    rayon = int(1.2 * (boites[:, 2:] - boites[:, :2]).max()) + 8
    reperes = {
        rang: {0: boites[rang]}
        for rang, (_, position) in enumerate(tranche)
        # Pendant un contact, la boîte peut contenir un autre joueur : ne pas s'y fier.
        if rang == 0 or (rang % RAPPEL == 0 and position.etat == Etat.SUIVI)
    }
    images = [image for image, _ in tranche]
    masques = contoureur.suivre(images, centres, rayon, reperes)
    for image, boite, masque, coin in zip(images, boites, masques, coins_zone(centres, rayon)):
        trouvee = boite_du_masque(masque[0], coin)
        fiable = trouvee is not None and iou(boite, trouvee[None])[0] >= IOU_MINIMUM
        yield image, Silhouette(masque[0], coin) if fiable else None
