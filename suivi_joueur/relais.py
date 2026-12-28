"""Module 4d : reprend le joueur par son contour quand sa piste s'arrête au milieu de l'image.

Dans un regroupement, le suivi par boîtes perd le joueur, puis repart sur lui sous un autre numéro. L'arbitre ne
sait pas toujours les réunir : au rugby, un coéquipier lui ressemble presque autant. SAM 2.1, lui, continue de suivre
sa silhouette. Si elle se pose durablement sur une piste née entre-temps, cette piste est celle du joueur : c'est un
rappel que le programme se donne tout seul.
"""

from __future__ import annotations

import itertools
from collections.abc import Callable
from pathlib import Path

import numpy as np

from . import arbitre, cible, plans, video
from .contour import boite_du_masque
from .geometrie import iou

DUREE_S = 3.5         # temps pendant lequel le contour cherche la suite
RECUL_S = 0.5         # le contour part au plus de ce temps avant la fin de la piste, là où le joueur est dégagé
IMAGES_MINIMUM = 8    # images où le contour et la nouvelle piste montrent le même joueur
IOU_VERDICT = 0.5
PART_MINIMUM = 0.7    # part de ces images parmi celles où la piste et le contour existent tous les deux
RAYON = 2.5           # demi-côté de la zone regardée, en hauteurs de joueur
PEU_VU_S = 2.0        # au-delà, l'arbitre connaît assez le joueur : s'il n'a pas réuni les pistes, le contour se trompe souvent

# Boîtes du contour, image par image, entre deux images, à partir d'une boîte connue.
Suiveur = Callable[[int, int, np.ndarray], list[np.ndarray | None]]


def prolonger(
    chemin_video: Path, pistes: np.ndarray, identites: dict[int, int], designees: list[int], nb_images: int,
    trou_max: int, suivre: Suiveur,
) -> tuple[dict[int, int], list[int]]:
    """Ajoute aux pistes désignées celles où le contour retrouve le joueur. Renvoie les identités et ces pistes."""
    infos, coupures = video.infos(chemin_video), plans.coupures(chemin_video)
    identites, designees, vus = dict(identites), list(designees), set()
    while True:
        toutes, du_joueur = cible.reprendre(pistes, identites, designees)
        positions = cible.trajectoire(toutes, du_joueur, nb_images, trou_max, infos.cadre, coupures)
        perte = next((n for n in pertes(positions, infos.cadre) if n not in vus), None)
        if perte is None or sum(p.piste is not None and p.etat != cible.Etat.MASQUE for p in positions[:perte + 1]) > PEU_VU_S * infos.ips:
            break
        vus.add(perte)
        debut = depart(positions, perte, round(RECUL_S * infos.ips))
        fin = min([perte + round(DUREE_S * infos.ips), nb_images - 1, *(c - 1 for c in coupures if c > perte)])
        contour = suivre(debut, fin, np.array(positions[debut].boite))
        suite = trouver_suite(toutes, du_joueur, contour, debut, perte)
        if suite is None:
            continue
        # Les autres pistes de cette identité ne suivent que si elles peuvent être le même joueur.
        occupees = {p.image for p in positions if p.boite is not None}
        for piste in arbitre.memes_pistes(identites, suite):
            if piste != suite and len(occupees.intersection(toutes[toutes[:, 6] == piste, 0])) > arbitre.CHEVAUCHEMENT_TOLERE:
                identites = {p: -1 - p if p == suite else i for p, i in identites.items()}
                break
        # Un rappel donné plus loin par l'utilisateur garde le dernier mot : la suite passe avant lui.
        debuts = [pistes[pistes[:, 6] == p, 0].min() for p in designees]
        rang = next((r for r, d in enumerate(debuts) if r and d > perte), len(designees))
        designees.insert(rang, suite)
    return identites, designees


def reunir(
    pistes: np.ndarray, identites: dict[int, int], designees: list[int],
) -> tuple[np.ndarray, dict[int, int]]:
    """Range les pistes retrouvées sous l'identité de la piste du clic, pour la page web."""
    if len(designees) < 2:
        return pistes, identites
    pistes, du_joueur = cible.reprendre(pistes, identites, designees)
    coupees = {int(p): -1 - int(p) for p in np.unique(pistes[:, 6]) if p not in identites}
    return pistes, identites | coupees | {p: identites[designees[0]] for p in du_joueur}


def pertes(positions: list[cible.Position], cadre: tuple[int, int]) -> list[int]:
    """Dernières images où le joueur est vu avant d'être perdu ou masqué au milieu de l'image."""
    trouvees = []
    for avant, apres in zip(positions, positions[1:]):
        if avant.piste is None or avant.etat == cible.Etat.MASQUE or apres.etat != cible.Etat.PERDU:
            continue
        x1, y1, x2, y2 = avant.boite
        marge = cible.BORD * (y2 - y1)
        if min(x1, y1, cadre[0] - x2, cadre[1] - y2) >= marge:
            trouvees.append(avant.image)
    return trouvees


def depart(positions: list[cible.Position], perte: int, recul: int) -> int:
    """Dernière image avant la perte où le joueur était dégagé, ou l'image de la perte."""
    for image in range(perte, max(perte - recul, 0) - 1, -1):
        if positions[image].etat in (cible.Etat.SUIVI, cible.Etat.REACQUIS):
            return image
        if positions[image].boite is None:
            break
    return perte


def trouver_suite(
    pistes: np.ndarray, du_joueur: list[int], contour: list[np.ndarray | None], debut: int, perte: int,
) -> int | None:
    """Piste née après la perte (à quelques images près) sur laquelle le contour reste posé."""
    accords: dict[int, list[float]] = {}
    for image, boite in enumerate(contour, debut):
        presentes = pistes[pistes[:, 0] == image]
        if boite is None or image <= perte or len(presentes) == 0:
            continue
        for piste, score in zip(presentes[:, 6].astype(int), iou(boite, presentes[:, 1:5])):
            accords.setdefault(piste, []).append(score)
    candidates = {}
    for piste, scores in accords.items():
        bons = np.array(scores) >= IOU_VERDICT
        nee = pistes[pistes[:, 6] == piste, 0].min()
        if (piste not in du_joueur and nee > perte - arbitre.CHEVAUCHEMENT_TOLERE
                and bons.sum() >= IMAGES_MINIMUM and bons.mean() >= PART_MINIMUM):
            candidates[piste] = nee
    return min(candidates, key=candidates.get) if candidates else None  # la première : les suivantes auront leur relais


def suiveur(chemin_video: Path, contoureur) -> Suiveur:
    def suivre(debut: int, fin: int, boite: np.ndarray) -> list[np.ndarray | None]:
        images = list(itertools.islice(video.lire(chemin_video), debut, fin + 1))
        centre = float(boite[0] + boite[2]) / 2, float(boite[1] + boite[3]) / 2
        masques = contoureur.suivre_point(images, centre, round(RAYON * (boite[3] - boite[1])), boite)
        return [boite_du_masque(masque, coin) for masque, coin in masques]
    return suivre
