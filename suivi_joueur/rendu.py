"""Module 5 : vidéo isolée, avec un cadre qui suit le joueur et un fond assombri."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from . import video
from .cible import Position
from .config import Rendu


def cadres(positions: list[Position], infos: video.InfosVideo, reglages: Rendu) -> np.ndarray:
    """Calcule un cadre (x, y, largeur, hauteur) par image, lissé et contenu dans l'image."""
    connues = [p for p in positions if p.boite]
    if not connues:
        raise ValueError("Le joueur n'a aucune position connue")
    reperes = [p.image for p in connues]
    boites = np.array([p.boite for p in connues])
    tous = [p.image for p in positions]
    # Sans position connue, np.interp garde la dernière : le cadre reste en place.
    centre_x = np.interp(tous, reperes, (boites[:, 0] + boites[:, 2]) / 2)
    centre_y = np.interp(tous, reperes, (boites[:, 1] + boites[:, 3]) / 2)
    taille = np.interp(tous, reperes, boites[:, 3] - boites[:, 1])

    sigma = reglages.lissage_s * infos.ips / 2
    centre_x, centre_y = _lisser(centre_x, sigma), _lisser(centre_y, sigma)
    # La taille varie avec la posture : un lissage plus fort évite un zoom nerveux.
    hauteur = _lisser(taille, 3 * sigma) * reglages.zoom

    rapport = reglages.largeur / reglages.hauteur
    hauteur = np.minimum(hauteur, min(infos.hauteur, infos.largeur / rapport))
    largeur = hauteur * rapport
    x = np.clip(centre_x - largeur / 2, 0, infos.largeur - largeur)
    y = np.clip(centre_y - hauteur / 2, 0, infos.hauteur - hauteur)
    return np.stack([x, y, largeur, hauteur], axis=1)


def _lisser(valeurs: np.ndarray, sigma: float) -> np.ndarray:
    """Moyenne pondérée centrée : pas de retard, car toute la vidéo est connue."""
    if sigma <= 0:
        return valeurs
    rayon = int(np.ceil(3 * sigma))
    poids = np.exp(-0.5 * (np.arange(-rayon, rayon + 1) / sigma) ** 2)
    return np.convolve(np.pad(valeurs, rayon, mode="edge"), poids / poids.sum(), mode="valid")


def rendre(chemin_video: Path, positions: list[Position], sortie: Path, reglages: Rendu) -> None:
    infos = video.infos(chemin_video)
    dimensions = (reglages.largeur, reglages.hauteur)
    cadrage = cadres(positions, infos, reglages)
    with video.Ecrivain(sortie, *dimensions, infos.ips) as ecrivain:
        for image, position, (x, y, largeur, hauteur) in zip(video.lire(chemin_video), positions, cadrage):
            echelle = reglages.largeur / largeur
            matrice = np.array([[echelle, 0, -x * echelle], [0, echelle, -y * echelle]])
            vue = cv2.warpAffine(image, matrice, dimensions, flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
            boite = None
            if position.boite:
                boite = (np.array(position.boite) - [x, y, x, y]) * echelle
            ecrivain.ecrire(_assombrir(vue, boite, reglages.assombrissement))


def _assombrir(vue: np.ndarray, boite: np.ndarray | None, force: float) -> np.ndarray:
    """Assombrit tout sauf une ellipse douce autour du joueur.

    Sans position, toute l'image est assombrie : on voit que le joueur est perdu.
    """
    hauteur, largeur = vue.shape[:2]
    reduction = 4  # le masque est flou : le calculer en petit suffit
    masque = np.zeros((hauteur // reduction, largeur // reduction), np.uint8)
    if boite is not None:
        x1, y1, x2, y2 = boite / reduction
        demi_h = 0.62 * (y2 - y1)
        demi_l = max(0.75 * (x2 - x1), 0.4 * demi_h)
        centre = (round((x1 + x2) / 2), round((y1 + y2) / 2))
        cv2.ellipse(masque, centre, (round(demi_l), round(demi_h)), 0, 0, 360, 255, -1)
        masque = cv2.GaussianBlur(masque, (0, 0), max(1.0, 0.08 * demi_h))
    masque = cv2.resize(masque, (largeur, hauteur), interpolation=cv2.INTER_LINEAR)
    sombre = cv2.convertScaleAbs(vue, alpha=1 - force)
    lumiere = cv2.merge([masque] * 3)
    return cv2.add(cv2.multiply(vue, lumiere, scale=1 / 255), cv2.multiply(sombre, 255 - lumiere, scale=1 / 255))
