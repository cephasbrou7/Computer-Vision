"""Module 5c : étiquette au-dessus du joueur et cercle à ses pieds."""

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
COULEUR = (0, 200, 255)  # jaune, en BGR
TEXTE = (20, 20, 20)
ECART = 10               # pixels entre la tête et la pointe de la flèche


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


class Etiquette:
    """Dessine le texte une seule fois, puis le colle sur chaque image."""

    def __init__(self, texte: str, hauteur_video: int) -> None:
        # Pillow plutôt qu'OpenCV, qui ne sait pas écrire « é » ou « ° ».
        police = ImageFont.truetype(POLICE, size=round(hauteur_video / 28))
        gauche, haut, droite, bas = police.getbbox(texte)
        marge = round(hauteur_video / 60)
        pointe = marge
        largeur, hauteur = round(droite - gauche) + 2 * marge, round(bas - haut) + 2 * marge
        dessin = Image.new("RGBA", (largeur, hauteur + pointe), (0, 0, 0, 0))
        crayon = ImageDraw.Draw(dessin)
        fond = COULEUR[::-1] + (255,)
        crayon.rounded_rectangle((0, 0, largeur - 1, hauteur - 1), radius=marge, fill=fond)
        milieu = largeur / 2
        crayon.polygon([(milieu - pointe, hauteur - 1), (milieu + pointe, hauteur - 1), (milieu, hauteur + pointe - 1)], fill=fond)
        crayon.text((marge - gauche, marge - haut), texte, font=police, fill=TEXTE + (255,))
        pixels = np.asarray(dessin)
        self.couleurs = pixels[:, :, 2::-1].astype(np.float32)
        self.opacite = pixels[:, :, 3:].astype(np.float32) / 255

    def dessiner(self, vue: np.ndarray, boite: np.ndarray, joueur: np.ndarray) -> None:
        """Dessine sur `vue`. `joueur` (0 à 255) indique où est sa silhouette : le cercle passe derrière."""
        x1, y1, x2, y2 = boite
        self._cercle(vue, ((x1 + x2) / 2, y2), 0.32 * (y2 - y1), joueur)
        hauteur, largeur = self.opacite.shape[:2]
        # L'étiquette reste entière dans l'image, même si le joueur est au bord.
        x = int(np.clip((x1 + x2 - largeur) / 2, 0, vue.shape[1] - largeur))
        y = int(np.clip(y1 - ECART - hauteur, 0, vue.shape[0] - hauteur))
        zone = vue[y:y + hauteur, x:x + largeur]
        zone[:] = zone * (1 - self.opacite) + self.couleurs * self.opacite

    @staticmethod
    def _cercle(vue: np.ndarray, centre: tuple[float, float], rayon: float, joueur: np.ndarray) -> None:
        trait = np.zeros(vue.shape[:2], np.uint8)
        axes = (max(1, round(rayon)), max(1, round(0.3 * rayon)))
        cv2.ellipse(trait, (round(centre[0]), round(centre[1])), axes, 0, 0, 360, 255, max(2, round(rayon / 14)), cv2.LINE_AA)
        x, y, largeur, hauteur = cv2.boundingRect(trait)
        if not largeur:  # pieds hors du cadre
            return
        cadre = np.s_[y:y + hauteur, x:x + largeur]
        opacite = np.minimum(trait[cadre], 255 - joueur[cadre])[:, :, None].astype(np.float32) / 255
        vue[cadre] = vue[cadre] * (1 - opacite) + np.array(COULEUR, np.float32) * opacite
