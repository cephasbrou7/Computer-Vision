"""Module 5e : statistiques affichées dans la vidéo.

Elles viennent seulement de l'état du joueur et des boîtes des autres à chaque image.
Vitesse, distance et position sur le terrain n'y figurent pas : la caméra bouge et le
terrain n'est pas repéré, donc ces chiffres seraient inventés.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .cible import Etat, Position
from .etiquette import APLATISSEMENT, boites_entieres, images_douteuses, pieds_caches

# Zone au sol autour du joueur, en hauteurs de joueur : 3 à 4 m de chaque côté.
RAYON_ZONE = 2.0
TAILLES = (0.6, 1.6)       # hors de ces rapports de taille, l'autre est bien plus loin ou plus près
NIVEAUX = (1, 3)           # aucun, 1 ou 2, 3 ou plus : plus sûr qu'un nombre exact dans un groupe serré
STABILITE_S = 0.5          # un voisin compté doit rester environ la moitié de cette durée


@dataclass(frozen=True)
class Passage:
    """Suite d'images où le joueur a une position. `fin` est exclue."""

    debut: int
    fin: int


@dataclass(frozen=True)
class Stats:
    ips: float
    visible: np.ndarray                 # booléen par image
    douteuse: np.ndarray                # booléen par image : suivi à vérifier
    passages: list[Passage]
    autour: np.ndarray | None           # nombre de joueurs proches par image, -1 sans position
    proches: list[np.ndarray] | None    # boîtes des joueurs dans la zone, à chaque image

    @property
    def total_s(self) -> float:
        return len(self.visible) / self.ips

    @property
    def visible_s(self) -> float:
        return float(self.visible.sum()) / self.ips

    @property
    def douteuse_s(self) -> float:
        return float(self.douteuse.sum()) / self.ips

    @property
    def plus_long(self) -> Passage | None:
        return max(self.passages, key=lambda p: p.fin - p.debut, default=None)

    def niveau(self, rang: int) -> int:
        """0 : personne autour, 1 : un ou deux joueurs, 2 : trois ou plus."""
        return int(np.digitize(self.autour[rang], NIVEAUX))

    @property
    def parts_niveaux(self) -> np.ndarray:
        """Part du temps à l'écran passée à chaque niveau."""
        return np.bincount(np.digitize(self.autour[self.visible], NIVEAUX), minlength=3) / max(1, self.visible.sum())

    def temps_visible(self, rang: int) -> float:
        """Temps à l'écran depuis le début de la vidéo, image `rang` comprise."""
        return float(self.visible[:rang + 1].sum()) / self.ips


def calculer(positions: list[Position], voisines: list[np.ndarray] | None, ips: float) -> Stats:
    visible = np.array([p.boite is not None for p in positions], dtype=bool)
    douteuse = images_douteuses(positions, ips) & visible
    proches = None
    if voisines is not None:
        boites = [None if p.boite is None else np.array(p.boite) for p in positions]
        boites = boites_entieres(boites, douteuse | pieds_caches(boites, voisines), ips)
        proches = [np.empty((0, 4)) if boite is None else dans_la_zone(boite, autres)
                   for boite, autres in zip(boites, voisines)]
    passages = _passages(visible)
    return Stats(ips, visible, douteuse, passages,
                 None if proches is None else _stabiliser([len(b) for b in proches], passages, ips), proches)


def dans_la_zone(boite: np.ndarray, autres: np.ndarray) -> np.ndarray:
    """Boîtes dont les pieds tombent dans la zone au sol autour du joueur."""
    if len(autres) == 0:
        return np.empty((0, 4))
    hauteur = boite[3] - boite[1]
    ecart_x = ((autres[:, 0] + autres[:, 2]) - (boite[0] + boite[2])) / 2
    ecart_y = autres[:, 3] - boite[3]
    dedans = np.hypot(ecart_x, ecart_y / APLATISSEMENT) <= RAYON_ZONE * hauteur
    rapport = (autres[:, 3] - autres[:, 1]) / hauteur
    return autres[dedans & (rapport >= TAILLES[0]) & (rapport <= TAILLES[1])]


def _passages(visible: np.ndarray) -> list[Passage]:
    bords = np.flatnonzero(np.diff(np.pad(visible.astype(int), 1)))
    return [Passage(int(debut), int(fin)) for debut, fin in bords.reshape(-1, 2)]


def _stabiliser(comptes: list[int], passages: list[Passage], ips: float) -> np.ndarray:
    """Médiane glissante dans chaque passage : une détection manquée ne fait pas clignoter le chiffre."""
    resultat = np.full(len(comptes), -1)
    rayon = round(STABILITE_S * ips / 2)
    for passage in passages:
        for rang in range(passage.debut, passage.fin):
            fenetre = comptes[max(passage.debut, rang - rayon):min(passage.fin, rang + rayon + 1)]
            resultat[rang] = int(np.median(fenetre))
    return resultat
