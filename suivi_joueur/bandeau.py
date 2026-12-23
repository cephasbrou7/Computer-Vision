"""Module 5d : bandeau de présentation au début de la vidéo isolée.

Le bandeau est posé sur l'image, sans ajouter d'images : le journal et la
vidéo gardent ainsi le même nombre d'images.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .config import Joueur

POLICES = Path(__file__).parent / "polices"
ORANGE, BLANC, VERT, VERT_TEXTE, ENCRE = "#F77F00", "#FFFFFF", "#009E60", "#00703F", "#17201B"
DUREE_S = 3.0
MOUVEMENT_S = 0.45
MARGE = 40  # distance au bord, pour une vidéo de 720 pixels de haut


def police(nom: str, taille: float) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(POLICES / f"{nom}.ttf", round(taille))


class Calque:
    """Dessin avec transparence, prêt à être posé sur une image OpenCV."""

    def __init__(self, dessin: Image.Image) -> None:
        pixels = np.asarray(dessin.convert("RGBA"))
        self.couleurs = pixels[:, :, 2::-1].astype(np.float32)
        self.opacite = pixels[:, :, 3:].astype(np.float32) / 255
        self.hauteur, self.largeur = pixels.shape[:2]

    def poser(self, vue: np.ndarray, x: int, y: int, force: float = 1.0, visible: float = 1.0) -> None:
        """`force` règle la transparence, `visible` la part de la largeur déjà déroulée."""
        zone = vue[y:y + self.hauteur, x:x + round(self.largeur * visible)]
        opacite = self.opacite[:zone.shape[0], :zone.shape[1]] * force
        zone[:] = zone * (1 - opacite) + self.couleurs[:zone.shape[0], :zone.shape[1]] * opacite


def progression(part: float) -> float:
    """Mouvement de 0 à 1 qui démarre vite et ralentit à l'arrivée."""
    return 1 - (1 - min(1.0, max(0.0, part))) ** 3


def place(vue: np.ndarray, calque: Calque, coin: str, marge: int) -> tuple[int, int]:
    """Position (x, y) d'un calque dans le coin choisi."""
    x = vue.shape[1] - marge - calque.largeur if coin == "bas_droite" else marge
    return x, vue.shape[0] - marge - calque.hauteur


class Presentation:
    """Bandeau d'identité, qui se déroule au début de la vidéo puis se replie."""

    def __init__(self, joueur: Joueur, nb_images: int, ips: float, largeur: int, hauteur: int) -> None:
        # Sur une vidéo très courte, la présentation et le bilan ne doivent pas se recouvrir.
        self.duree = min(DUREE_S * ips, nb_images / 3)
        self._mouvement = max(1.0, MOUVEMENT_S * ips)
        echelle = hauteur / 720
        # Sans nom connu, l'équipe sert de titre.
        titre, *infos = [texte for texte in (joueur.nom, joueur.equipe, joueur.poste, joueur.competition) if texte] or [""]
        self._calque = Calque(_dessiner(joueur.numero, titre, " · ".join(infos), echelle, largeur - 2 * MARGE * echelle))
        self._marge = round(MARGE * echelle)
        self._coin = joueur.coin

    def poser(self, vue: np.ndarray, rang: int) -> None:
        if rang < self.duree:
            part = progression(min(rang + 1, self.duree - rang) / self._mouvement)
            self._calque.poser(vue, *place(vue, self._calque, self._coin, self._marge), visible=part)


def _dessiner(numero: int | str, nom: str, ligne: str, echelle: float, largeur_max: float) -> Image.Image:
    """Dessine un bandeau, en le réduisant si le texte est trop long pour l'image."""
    hauteur, cote = round(112 * echelle), round(112 * echelle) if numero != "" else 0
    fonte_titre, fonte_ligne = police("Anton-Regular", 37 * echelle), police("BarlowCondensed-SemiBold", 25 * echelle)
    nom = nom.upper()
    marge = round(24 * echelle)
    texte = max(fonte_titre.getlength(nom), fonte_ligne.getlength(ligne))
    largeur = round(cote + 2.3 * marge + texte)
    image = Image.new("RGBA", (largeur, hauteur), BLANC)
    crayon = ImageDraw.Draw(image)
    if cote:
        crayon.rectangle((0, 0, cote - 1, hauteur), fill=ORANGE)
        crayon.text((cote / 2, hauteur / 2), str(numero), font=police("Anton-Regular", 62 * echelle), fill=BLANC, anchor="mm")
    # Sans deuxième ligne, le titre est centré au-dessus de la frise.
    crayon.text((cote + marge, (48 if ligne else 65) * echelle), nom, font=fonte_titre, fill=ENCRE, anchor="ls")
    crayon.text((cote + marge, 82 * echelle), ligne, font=fonte_ligne, fill=VERT_TEXTE, anchor="ls")
    motif(crayon, cote, largeur, hauteur, echelle)
    if largeur > largeur_max:
        image = image.resize((round(largeur_max), round(hauteur * largeur_max / largeur)), Image.Resampling.LANCZOS)
    return image


def motif(crayon: ImageDraw.ImageDraw, gauche: int, droite: int, bas: int, echelle: float) -> None:
    """Bande verte en bas du bandeau, avec des triangles orange et des losanges blancs."""
    haut = bas - 16 * echelle
    crayon.rectangle((gauche, haut, droite, bas), fill=VERT)
    x = float(gauche)
    while x < droite:
        crayon.polygon([(x, bas), (x + 8 * echelle, haut), (x + 16 * echelle, bas)], fill=ORANGE)
        crayon.polygon([(x + dx * echelle, haut + dy * echelle) for dx, dy in ((24, 3), (29, 8), (24, 13), (19, 8))], fill=BLANC)
        x += 32 * echelle
