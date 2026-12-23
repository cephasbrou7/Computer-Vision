"""Module 5b : vidéo isolée, avec un cadre qui suit le joueur et un fond assombri."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

import cv2
import numpy as np

from . import video
from .bandeau import Bandeaux
from .cible import Position
from .config import Joueur, Rendu
from .etiquette import Etiquette, boites_lissees, images_douteuses
from .geometrie import lisser
from .silhouette import Silhouette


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
    centre_x, centre_y = lisser(centre_x, sigma), lisser(centre_y, sigma)
    # La taille varie avec la posture : un lissage plus fort évite un zoom nerveux.
    rapport = reglages.largeur / reglages.hauteur
    plan_large = min(infos.hauteur, infos.largeur / rapport)
    hauteur = np.minimum(taille * reglages.zoom, plan_large)
    # Joueur perdu : le cadre s'élargit au lieu de rester zoomé sur un endroit vide.
    hauteur[[p.boite is None for p in positions]] = plan_large
    hauteur = lisser(hauteur, 3 * sigma)
    largeur = hauteur * rapport
    x = np.clip(centre_x - largeur / 2, 0, infos.largeur - largeur)
    y = np.clip(centre_y - hauteur / 2, 0, infos.hauteur - hauteur)
    return np.stack([x, y, largeur, hauteur], axis=1)


def rendre(
    images: Iterable[tuple[np.ndarray, Silhouette | None]], positions: list[Position],
    infos: video.InfosVideo, sortie: Path, reglages: Rendu,
    voisines: list[np.ndarray] | None = None, joueur: Joueur | None = None,
) -> None:
    """Écrit la vidéo isolée.

    `images` associe à chaque image la silhouette du joueur, ou None. `voisines` donne
    les boîtes des autres joueurs, pour que l'étiquette ne les cache pas. Sans `joueur`,
    la vidéo n'a ni étiquette ni bandeau.
    """
    dimensions = (reglages.largeur, reglages.hauteur)
    cadrage = cadres(positions, infos, reglages)
    etiquette = Etiquette(joueur.etiquette, reglages.hauteur) if joueur and joueur.etiquette else None
    bandeaux = Bandeaux(joueur, positions, infos.ips, *dimensions) if joueur and joueur.etiquette else None
    douteuses = images_douteuses(positions, infos.ips)
    boites = boites_lissees(positions, reglages.lissage_s * infos.ips / 6)
    levees = _levees(etiquette, boites, voisines, cadrage, reglages, infos.ips) if etiquette and voisines else np.zeros(len(boites))
    with video.Ecrivain(sortie, *dimensions, infos.ips) as ecrivain:
        for (image, silhouette), position, boite, levee, douteuse, (x, y, largeur, _) in zip(
                images, positions, boites, levees, douteuses, cadrage):
            echelle = reglages.largeur / largeur
            matrice = np.array([[echelle, 0, -x * echelle], [0, echelle, -y * echelle]])
            vue = cv2.warpAffine(image, matrice, dimensions, flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
            if silhouette is not None:
                lumiere = _lumiere_silhouette(silhouette, (x, y), echelle, dimensions)
            elif position.boite:
                lumiere = _lumiere_halo((np.array(position.boite) - [x, y, x, y]) * echelle, dimensions)
            else:  # joueur perdu : toute l'image est assombrie
                lumiere = np.zeros(dimensions[::-1], np.uint8)
            vue = _assombrir(vue, lumiere, reglages.assombrissement)
            if etiquette and boite is not None:
                devant = lumiere if silhouette is not None else np.zeros_like(lumiere)
                etiquette.dessiner(vue, (boite - [x, y, x, y]) * echelle, devant, levee, douteuse)
            if bandeaux:
                bandeaux.poser(vue, position.image - positions[0].image)
            ecrivain.ecrire(vue)


def _levees(
    etiquette: Etiquette, boites: list[np.ndarray | None], voisines: list[np.ndarray],
    cadrage: np.ndarray, reglages: Rendu, ips: float,
) -> np.ndarray:
    """Hauteur ajoutée à l'étiquette à chaque image, lissée pour qu'elle glisse au lieu de sauter."""
    levees = np.zeros(len(boites))
    for rang, (boite, autres, (x, y, largeur, _)) in enumerate(zip(boites, voisines, cadrage)):
        if boite is not None:
            origine, echelle = np.array([x, y, x, y]), reglages.largeur / largeur
            levees[rang] = etiquette.hauteur_libre((boite - origine) * echelle, (autres - origine) * echelle)
    return lisser(levees, reglages.lissage_s * ips / 3)


def _lumiere_silhouette(
    silhouette: Silhouette, origine: tuple[float, float], echelle: float, dimensions: tuple[int, int],
) -> np.ndarray:
    """Zone claire qui suit le contour du joueur, avec un bord adouci."""
    decalage = (silhouette.coin - np.array(origine)) * echelle
    matrice = np.array([[echelle, 0, decalage[0]], [0, echelle, decalage[1]]])
    masque = cv2.warpAffine(silhouette.masque.astype(np.uint8) * 255, matrice, dimensions, flags=cv2.INTER_LINEAR)
    # Élargir un peu avant d'adoucir : le bord du joueur ne doit pas être assombri.
    masque = cv2.dilate(masque, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    return cv2.GaussianBlur(masque, (0, 0), 3)


def _lumiere_halo(boite: np.ndarray, dimensions: tuple[int, int]) -> np.ndarray:
    """Ellipse claire et douce autour du joueur, quand son contour n'est pas disponible."""
    largeur, hauteur = dimensions
    reduction = 4  # le halo est flou : le calculer en petit suffit
    masque = np.zeros((hauteur // reduction, largeur // reduction), np.uint8)
    x1, y1, x2, y2 = boite / reduction
    demi_h = 0.62 * (y2 - y1)
    demi_l = max(0.75 * (x2 - x1), 0.4 * demi_h)
    centre = (round((x1 + x2) / 2), round((y1 + y2) / 2))
    cv2.ellipse(masque, centre, (round(demi_l), round(demi_h)), 0, 0, 360, 255, -1)
    masque = cv2.GaussianBlur(masque, (0, 0), max(1.0, 0.08 * demi_h))
    return cv2.resize(masque, dimensions, interpolation=cv2.INTER_LINEAR)


def _assombrir(vue: np.ndarray, lumiere: np.ndarray, force: float) -> np.ndarray:
    sombre = cv2.convertScaleAbs(vue, alpha=1 - force)
    lumiere = cv2.merge([lumiere] * 3)
    return cv2.add(cv2.multiply(vue, lumiere, scale=1 / 255), cv2.multiply(sombre, 255 - lumiere, scale=1 / 255))
