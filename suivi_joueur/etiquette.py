"""Module 5c : étiquette discrète au-dessus du joueur et cercle fin à ses pieds."""

from __future__ import annotations

from pathlib import Path

import cv2
import matplotlib
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .cible import Position
from .geometrie import lisser

# Police livrée avec matplotlib : elle contient les accents, contrairement à celle de Pillow.
POLICE = Path(matplotlib.get_data_path()) / "fonts/ttf/DejaVuSans-Bold.ttf"
COULEUR = (0, 200, 255)    # jaune, en BGR
FOND = (15, 20, 30, 150)   # bandeau sombre et translucide : le jeu reste visible derrière
RELEVE_MAXIMALE = 4        # en hauteurs de bandeau


def boites_lissees(positions: list[Position], sigma: float) -> list[np.ndarray | None]:
    """Boîtes sans tremblement. Chaque présence est lissée à part, pour ne pas glisser pendant une absence."""
    resultat: list[np.ndarray | None] = [None] * len(positions)
    debut = 0
    while debut < len(positions):
        fin = debut
        while fin < len(positions) and positions[fin].boite is not None:
            fin += 1
        if fin > debut:
            boites = np.array([p.boite for p in positions[debut:fin]], dtype=float)
            resultat[debut:fin] = list(np.stack([lisser(colonne, sigma) for colonne in boites.T], axis=1))
        debut = fin + 1
    return resultat


def boites_voisines(pistes: np.ndarray, positions: list[Position]) -> list[np.ndarray]:
    """Boîtes des autres joueurs à chaque image, que l'étiquette ne doit pas recouvrir."""
    voisines = []
    for position in positions:
        presents = pistes[pistes[:, 0] == position.image]
        voisines.append(presents[presents[:, 6] != position.piste][:, 1:5])
    return voisines


class Etiquette:
    """Petit bandeau translucide relié à la tête par un trait fin. Le texte n'est dessiné qu'une fois."""

    def __init__(self, texte: str, hauteur_video: int) -> None:
        # Pillow plutôt qu'OpenCV, qui ne sait pas écrire « é » ou « ° ».
        police = ImageFont.truetype(POLICE, size=round(hauteur_video / 42))
        gauche, haut, droite, bas = police.getbbox(texte)
        marge = round(hauteur_video / 110)
        filet = max(2, hauteur_video // 360)
        largeur, hauteur = round(droite - gauche) + 2 * marge, round(bas - haut) + 2 * marge + filet
        dessin = Image.new("RGBA", (largeur, hauteur), FOND)
        crayon = ImageDraw.Draw(dessin)
        crayon.rectangle((0, hauteur - filet, largeur, hauteur), fill=COULEUR[::-1] + (255,))
        crayon.text((marge - gauche, marge - haut), texte, font=police, fill=(255, 255, 255, 255))
        pixels = np.asarray(dessin)
        self.couleurs = pixels[:, :, 2::-1].astype(np.float32)
        self.opacite = pixels[:, :, 3:].astype(np.float32) / 255
        self.ecart = round(hauteur_video / 40)  # entre la tête et le bandeau

    def hauteur_libre(self, boite: np.ndarray, voisines: np.ndarray) -> float:
        """De combien relever le bandeau pour ne cacher aucun autre joueur (0 si ce n'est pas possible)."""
        hauteur, largeur = self.opacite.shape[:2]
        milieu, bas = (boite[0] + boite[2]) / 2, boite[1] - self.ecart
        dans_la_colonne = voisines[(voisines[:, 0] < milieu + largeur / 2) & (voisines[:, 2] > milieu - largeur / 2)]
        for levee in np.arange(0, RELEVE_MAXIMALE * hauteur + 1, hauteur / 2):
            genes = (dans_la_colonne[:, 1] < bas - levee) & (dans_la_colonne[:, 3] > bas - levee - hauteur)
            if not genes.any():
                return float(levee)
        return 0.0

    def dessiner(self, vue: np.ndarray, boite: np.ndarray, joueur: np.ndarray, levee: float = 0.0) -> None:
        """Dessine sur `vue`. `joueur` (0 à 255) indique où est sa silhouette : le cercle passe derrière."""
        x1, y1, x2, y2 = boite
        self._cercle(vue, ((x1 + x2) / 2, y2), 0.28 * (y2 - y1), joueur)
        hauteur, largeur = self.opacite.shape[:2]
        # Le bandeau reste entier dans l'image, même si le joueur est au bord.
        x = int(np.clip((x1 + x2 - largeur) / 2, 0, vue.shape[1] - largeur))
        y = int(np.clip(y1 - self.ecart - levee - hauteur, 0, vue.shape[0] - hauteur))
        milieu, tete = round((x1 + x2) / 2), round(y1) - 4
        if tete > y + hauteur:
            cv2.line(vue, (milieu, y + hauteur), (milieu, tete), COULEUR, 1, cv2.LINE_AA)
        zone = vue[y:y + hauteur, x:x + largeur]
        zone[:] = zone * (1 - self.opacite) + self.couleurs * self.opacite

    @staticmethod
    def _cercle(vue: np.ndarray, centre: tuple[float, float], rayon: float, joueur: np.ndarray) -> None:
        trait = np.zeros(vue.shape[:2], np.uint8)
        axes = (max(1, round(rayon)), max(1, round(0.3 * rayon)))
        cv2.ellipse(trait, (round(centre[0]), round(centre[1])), axes, 0, 0, 360, 255, 2, cv2.LINE_AA)
        x, y, largeur, hauteur = cv2.boundingRect(trait)
        if not largeur:  # pieds hors du cadre
            return
        cadre = np.s_[y:y + hauteur, x:x + largeur]
        opacite = 0.8 * np.minimum(trait[cadre], 255 - joueur[cadre])[:, :, None].astype(np.float32) / 255
        vue[cadre] = vue[cadre] * (1 - opacite) + np.array(COULEUR, np.float32) * opacite
