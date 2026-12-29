"""Module 4d : deux suivis du même joueur se relaient.

Deux détecteurs ne perdent pas le joueur aux mêmes moments. Quand le premier suivi le perd,
le second prend la suite, à condition qu'ils aient désigné le même joueur juste avant.
"""

from __future__ import annotations

from collections import deque

import numpy as np

from .cible import Etat, Position
from .geometrie import iou
from .stats import reunir

MEMOIRE = 15    # dernières images où les deux suivis donnent une position
ACCORD = 0.5    # part de ces images où ils doivent montrer le même joueur
MEME_BOITE = 0.5  # IoU à partir duquel ils montrent le même joueur

CONTRAIRE = 0.1   # IoU sous lequel les deux suivis montrent deux endroits différents
DUREE_CONTRAIRE = 5  # images de suite avant de ne plus croire le suivi habituel
REUNION_S = 0.5
COUPE_ALARME = 0.4  # `arbitre.coupe_contact` du troisième suivi, qui sert seulement à l'alarme (banc/rugby5.md)


def controler(suivi: list[Position], temoin: list[Position]) -> list[Position]:
    """Renvoie `suivi`, avec PERDU partout où `temoin` montre nettement un autre endroit pendant plusieurs images."""
    resultat, debut = list(suivi), None
    for image, (position, autre) in enumerate(zip(suivi, temoin)):
        contraire = None not in (position.boite, autre.boite) and iou(
            np.array(position.boite), np.array([autre.boite]))[0] < CONTRAIRE
        if not contraire:
            debut = None
            continue
        debut = image if debut is None else debut
        if image - debut + 1 >= DUREE_CONTRAIRE:
            for perdue in range(debut, image + 1):
                resultat[perdue] = Position(perdue, Etat.PERDU)
    return resultat


def desaccords(suivi: list[Position], temoins: list[list[Position]], ips: float) -> list[tuple[int, int]]:
    """Moments à vérifier à l'œil dans `suivi`, car un témoin montre un autre endroit : [début, fin exclue].

    Ceux séparés par moins d'une demi-seconde sont réunis.
    """
    ecartees = np.zeros(len(suivi), dtype=bool)
    for temoin in temoins:
        ecartees |= [avant.boite is not None and apres.boite is None for avant, apres in zip(suivi, controler(suivi, temoin))]
    return reunir(ecartees, round(REUNION_S * ips))


def relayer(principal: list[Position], secours: list[Position], clic: int) -> tuple[list[Position], np.ndarray]:
    """Renvoie une position par image, et le suivi utilisé à chaque image (0 : principal, 1 : secours).

    On part de l'image du clic, vers la fin puis vers le début de la vidéo. Le suivi actif garde la main tant qu'il
    voit le joueur, même si l'autre n'est pas d'accord.
    """
    suivis = (principal, secours)
    resultat, choix = list(principal), np.zeros(len(principal), dtype=int)
    depart = int(principal[clic].boite is None and secours[clic].boite is not None)
    for images in (range(clic, len(principal)), range(clic, -1, -1)):
        actif, accords = depart, deque(maxlen=MEMOIRE)
        for image in images:
            if (suivis[actif][image].boite is None and suivis[1 - actif][image].boite is not None
                    and accords and np.mean(accords) >= ACCORD):
                actif = 1 - actif
            boites = [suivi[image].boite for suivi in suivis]
            if None not in boites:
                accords.append(iou(np.array(boites[0]), np.array(boites[1:]))[0] >= MEME_BOITE)
            resultat[image], choix[image] = suivis[actif][image], actif
    return resultat, choix
