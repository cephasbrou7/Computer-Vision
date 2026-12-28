"""Aide à choisir l'image du clic : celle où le joueur est dégagé.

Un seul clic suffit, sur n'importe quelle image : le joueur est ensuite suivi vers l'avant et vers l'arrière. Cliquer
quand il est collé à un autre ou au bord de l'image est la première cause d'erreur au rugby. Le programme propose donc
une photo de chaque joueur au moment où il est seul le plus longtemps. À l'utilisateur d'y reconnaître le sien.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

import cv2
import numpy as np

from .geometrie import iou

CONTACT = 0.02  # IoU avec un autre joueur à partir duquel les deux se touchent
BORD = 0.15     # distance minimale au bord de l'image, en hauteurs de joueur
TROU = 3        # images ; un passage continue malgré un manque aussi bref


def degages(boites: np.ndarray, cadre: tuple[int, int]) -> np.ndarray:
    """Pour chaque joueur d'une même image, dit s'il est entier et si personne ne le touche."""
    boites = np.asarray(boites, dtype=float).reshape(-1, 4)
    x1, y1, x2, y2 = boites.T
    au_bord = np.minimum.reduce([x1, y1, cadre[0] - x2, cadre[1] - y2]) < BORD * (y2 - y1)
    touche = [np.delete(iou(boite, boites), rang).max(initial=0.0) >= CONTACT for rang, boite in enumerate(boites)]
    return ~au_bord & ~np.array(touche, dtype=bool)


@dataclass
class Vue:
    """Le meilleur moment pour cliquer sur un joueur : le milieu du plus long passage où il est dégagé."""
    image: int
    boite: tuple[float, float, float, float]
    degage: int  # images de ce passage
    suivi: int   # images où le programme pense voir ce joueur, dans toute la vidéo


def meilleures_vues(pistes: np.ndarray, identites: dict[int, int], cadre: tuple[int, int]) -> list[Vue]:
    """Une vue par joueur reconnu, celui qui reste dégagé le plus longtemps d'abord. Un joueur jamais dégagé n'y est pas."""
    libres = np.zeros(len(pistes), dtype=bool)
    for numero in np.unique(pistes[:, 0]):
        rangs = np.flatnonzero(pistes[:, 0] == numero)
        libres[rangs] = degages(pistes[rangs, 1:5], cadre)
    vues: dict[int, Vue] = {}
    for piste in np.unique(pistes[libres, 6]):
        lignes = pistes[libres & (pistes[:, 6] == piste)]
        lignes = lignes[np.argsort(lignes[:, 0])]
        passage = max(np.split(lignes, np.flatnonzero(np.diff(lignes[:, 0]) > TROU) + 1), key=len)
        identite = identites[int(piste)]
        if identite not in vues or len(passage) > vues[identite].degage:
            milieu = passage[len(passage) // 2]
            suivi = sum(int((pistes[:, 6] == p).sum()) for p, i in identites.items() if i == identite)
            vues[identite] = Vue(int(milieu[0]), tuple(float(v) for v in milieu[1:5]), len(passage), suivi)
    return sorted(vues.values(), key=lambda vue: -vue.degage)


def planche(images: Iterable[np.ndarray], vues: list[Vue], ips: float) -> np.ndarray:
    """Une photo par vue, numérotée dans l'ordre de la liste, avec le temps où elle a été prise."""
    largeur, hauteur, colonnes = 200, 260, 6
    dessin = np.full((hauteur * -(-len(vues) // colonnes), largeur * colonnes, 3), 255, np.uint8)
    par_image: dict[int, list[int]] = {}
    for rang, vue in enumerate(vues):
        par_image.setdefault(vue.image, []).append(rang)
    for numero, image in enumerate(images):
        for rang in par_image.get(numero, []):
            x1, y1, x2, y2 = vues[rang].boite
            haut = 1.3 * (y2 - y1)
            zone = max(1, round(haut * largeur / (hauteur - 30))), max(1, round(haut))
            photo = cv2.getRectSubPix(image, zone, ((x1 + x2) / 2, (y1 + y2) / 2))
            haut_case, gauche = rang // colonnes * hauteur, rang % colonnes * largeur
            dessin[haut_case + 30:haut_case + hauteur, gauche:gauche + largeur] = cv2.resize(photo, (largeur, hauteur - 30))
            cv2.putText(dessin, f"{rang + 1}  ({numero / ips:.1f} s)", (gauche + 6, haut_case + 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
    return dessin
