"""Modules 1 et 4c : désignation du joueur, puis état du joueur à chaque image."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

import numpy as np

from . import plans
from .geometrie import iou

TOLERANCE = 0.25  # distance acceptée entre le clic et le joueur, en hauteurs de joueur
DELAI = 5  # une piste n'est confirmée qu'après quelques images : on la cherche jusque-là
TROU_COURT = 5  # images ; un manque aussi bref est un raté du détecteur, même au bord de l'image
BORD = 0.1  # distance au bord de l'image, en hauteurs de joueur, à partir de laquelle il peut en sortir
MEME_BOITE = 0.5  # IoU à partir duquel une piste et la détection cliquée montrent le même joueur
CONTACT = 0.3  # IoU avec un autre joueur à partir duquel l'identité est incertaine


class Etat(str, Enum):
    SUIVI = "SUIVI"        # le joueur est vu
    DOUTE = "DOUTE"        # il est vu, mais un autre joueur le chevauche
    MASQUE = "MASQUE"      # il disparaît brièvement : sa boîte est interpolée
    PERDU = "PERDU"        # aucune position fiable
    REACQUIS = "REACQUIS"  # première image où l'arbitre le retrouve


@dataclass
class Position:
    image: int
    etat: Etat
    piste: int | None = None
    boite: tuple[float, float, float, float] | None = None
    confiance: float | None = None


def designer(pistes: np.ndarray, image: int, point: tuple[float, float]) -> int:
    """Renvoie le numéro de la piste désignée par un clic sur une image.

    On cherche d'abord un joueur sous le clic, y compris juste après : un voisin
    déjà suivi ne doit pas prendre la place d'un joueur détecté un peu plus tard.
    """
    for tolerance in (0.0, TOLERANCE):
        for numero in range(image, image + DELAI + 1):
            piste = _piste_proche(pistes[pistes[:, 0] == numero], point, tolerance)
            if piste is not None:
                return piste
    raise ValueError(f"Aucun joueur près du point ({point[0]:g}, {point[1]:g}) sur l'image {image}")


def a_confirmer(
    detections: np.ndarray, pistes: np.ndarray, image: int, point: tuple[float, float], confiance_nouvelle: float,
) -> int | None:
    """Rang de la détection cliquée, si elle était trop incertaine pour que le suivi commence sur elle.

    Renvoie None quand le clic désigne déjà une piste qui commence au même endroit : il n'y a rien à corriger.
    """
    rangs = np.flatnonzero(detections[:, 0] == image)
    rang = _piste_proche(np.column_stack([detections[rangs, :6], rangs]), point, 0.0)
    if rang is None or detections[rang, 5] >= confiance_nouvelle:
        return None
    try:
        piste = designer(pistes, image, point)
    except ValueError:
        return rang
    suite = pistes[(pistes[:, 6] == piste) & (pistes[:, 0] >= image)]
    return None if iou(detections[rang, 1:5], suite[:1, 1:5])[0] >= MEME_BOITE else rang


def reprendre(pistes: np.ndarray, identites: dict[int, int], designees: list[int]) -> tuple[np.ndarray, list[int]]:
    """Réunit les pistes désignées par le premier point et par les rappels, dans cet ordre.

    Un rappel corrige aussi une erreur : dès que commence la piste qu'il désigne, ce qui
    était suivi jusque-là n'est plus le joueur. Renvoie les pistes et celles du joueur.
    """
    pistes = pistes.copy()
    du_joueur: list[int] = []
    for designee in designees:
        if designee in du_joueur:
            continue
        debut = pistes[pistes[:, 6] == designee, 0].min()
        for ancienne in du_joueur:
            suite = (pistes[:, 6] == ancienne) & (pistes[:, 0] >= debut)
            pistes[suite, 6] = pistes[:, 6].max() + 1
        du_joueur += [p for p, identite in identites.items() if identite == identites[designee] and p not in du_joueur]
    return pistes, sorted(p for p in du_joueur if (pistes[:, 6] == p).any())


def _piste_proche(presentes: np.ndarray, point: tuple[float, float], tolerance: float) -> int | None:
    if len(presentes) == 0:
        return None
    x, y = point
    x1, y1, x2, y2 = presentes[:, 1:5].T
    ecart = np.hypot(np.maximum(np.maximum(x1 - x, x - x2), 0), np.maximum(np.maximum(y1 - y, y - y2), 0))
    au_centre = np.hypot((x1 + x2) / 2 - x, (y1 + y2) / 2 - y)
    choix = np.lexsort((au_centre, ecart))[0]  # boîte la plus proche, puis centre le plus proche
    if ecart[choix] > tolerance * (y2 - y1)[choix]:
        return None
    return int(presentes[choix, 6])


def trajectoire(
    pistes: np.ndarray, du_joueur: list[int], nb_images: int, trou_max: int, cadre: tuple[int, int] | None = None,
    coupures: tuple[int, ...] = (),
) -> list[Position]:
    """Donne une position par image, à partir de toutes les pistes attribuées au joueur.

    Une absence d'au plus `trou_max` images est interpolée ; au-delà, le joueur est perdu.
    `cadre` est la taille (largeur, hauteur) de la vidéo : un joueur qui disparaît ou revient
    au bord de l'image en est sorti, donc il est perdu lui aussi pendant ce temps. Rien n'est interpolé entre deux plans.
    """
    lignes = pistes[np.isin(pistes[:, 6], du_joueur)]
    if len(lignes) == 0:
        raise ValueError(f"Pistes inconnues : {du_joueur}")
    # Deux pistes du joueur peuvent se croiser sur quelques images : garder la plus sûre.
    vues = {int(ligne[0]): ligne for ligne in lignes[np.argsort(lignes[:, 5])]}

    positions = [Position(image, Etat.PERDU) for image in range(nb_images)]
    precedente = None
    for image in sorted(vues):
        ligne = vues[image]
        etat = Etat.DOUTE if _au_contact(ligne, pistes) else Etat.SUIVI
        if precedente is not None:
            absence = image - precedente - 1
            sorti = cadre is not None and absence > TROU_COURT and (
                _au_bord(vues[precedente], cadre) or _au_bord(ligne, cadre))
            if absence <= trou_max and not sorti and plans.plan(precedente, coupures) == plans.plan(image, coupures):
                _interpoler(positions, vues[precedente], ligne)
            if ligne[6] != vues[precedente][6]:
                etat = Etat.REACQUIS
        positions[image] = Position(image, etat, int(ligne[6]), tuple(map(float, ligne[1:5])), float(ligne[5]))
        precedente = image
    return positions


def _au_contact(ligne: np.ndarray, pistes: np.ndarray) -> bool:
    autres = pistes[(pistes[:, 0] == ligne[0]) & (pistes[:, 6] != ligne[6])]
    return len(autres) > 0 and iou(ligne[1:5], autres[:, 1:5]).max() >= CONTACT


def _au_bord(ligne: np.ndarray, cadre: tuple[int, int]) -> bool:
    x1, y1, x2, y2 = ligne[1:5]
    marge = BORD * (y2 - y1)
    return min(x1, y1, cadre[0] - x2, cadre[1] - y2) < marge


def _interpoler(positions: list[Position], avant: np.ndarray, apres: np.ndarray) -> None:
    debut, fin = int(avant[0]), int(apres[0])
    for image in range(debut + 1, fin):
        part = (image - debut) / (fin - debut)
        boite = (1 - part) * avant[1:5] + part * apres[1:5]
        positions[image] = Position(image, Etat.MASQUE, int(avant[6]), tuple(map(float, boite)))
