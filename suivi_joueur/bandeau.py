"""Module 5d : bandeau de présentation au début et à la fin de la vidéo isolée.

Les bandeaux sont posés sur l'image, sans ajouter d'images : le journal et la
vidéo gardent ainsi le même nombre d'images.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .cible import Position
from .config import Joueur

POLICES = Path(__file__).parent / "polices"
ORANGE, BLANC, VERT, VERT_TEXTE, ENCRE = "#F77F00", "#FFFFFF", "#009E60", "#00703F", "#17201B"
DUREE_S = 3.0
FONDU_S = 0.3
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

    def poser(self, vue: np.ndarray, x: int, y: int, force: float = 1.0) -> None:
        zone = vue[y:y + self.hauteur, x:x + self.largeur]
        opacite = self.opacite[:zone.shape[0], :zone.shape[1]] * force
        zone[:] = zone * (1 - opacite) + self.couleurs[:zone.shape[0], :zone.shape[1]] * opacite


class Bandeaux:
    """Présentation du joueur au début, bilan du suivi à la fin."""

    def __init__(self, joueur: Joueur, positions: list[Position], ips: float, largeur: int, hauteur: int) -> None:
        self._total = len(positions)
        # Sur une vidéo très courte, les deux bandeaux ne doivent pas se recouvrir.
        self._duree = min(DUREE_S * ips, self._total / 3)
        self._fondu = max(1.0, FONDU_S * ips)
        echelle = hauteur / 720
        # Sans nom connu, l'équipe sert de titre.
        titre, *infos = [texte for texte in (joueur.nom, joueur.equipe, joueur.poste, joueur.competition) if texte] or [""]
        suivies = sum(position.boite is not None for position in positions)
        bilan = f"Suivi pendant {suivies / ips:.0f} s sur {self._total / ips:.0f} s"
        place = largeur - 2 * MARGE * echelle
        self._debut = Calque(_dessiner(joueur.numero, titre, " · ".join(infos), echelle, place))
        self._fin = Calque(_dessiner(joueur.numero, titre, bilan, echelle, place))
        self._marge = round(MARGE * echelle)
        self._a_droite = joueur.coin == "bas_droite"

    def poser(self, vue: np.ndarray, rang: int) -> None:
        restantes = self._total - 1 - rang
        if rang < self._duree:
            calque, bord = self._debut, min(rang + 1, self._duree - rang)
        elif restantes < self._duree:
            # Pas de fondu à la dernière image : le bilan reste affiché jusqu'au bout.
            calque, bord = self._fin, self._duree - restantes
        else:
            return
        x = vue.shape[1] - self._marge - calque.largeur if self._a_droite else self._marge
        calque.poser(vue, x, vue.shape[0] - self._marge - calque.hauteur, min(1.0, bord / self._fondu))


def _dessiner(numero: int | str, nom: str, ligne: str, echelle: float, place: float) -> Image.Image:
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
    _frise(crayon, cote, largeur, hauteur, echelle)
    if largeur > place:
        image = image.resize((round(place), round(hauteur * place / largeur)), Image.Resampling.LANCZOS)
    return image


def _frise(crayon: ImageDraw.ImageDraw, gauche: int, droite: int, bas: int, echelle: float) -> None:
    """Bande verte en bas du bandeau, avec des triangles orange et des losanges blancs."""
    haut = bas - 16 * echelle
    crayon.rectangle((gauche, haut, droite, bas), fill=VERT)
    x = float(gauche)
    while x < droite:
        crayon.polygon([(x, bas), (x + 8 * echelle, haut), (x + 16 * echelle, bas)], fill=ORANGE)
        crayon.polygon([(x + dx * echelle, haut + dy * echelle) for dx, dy in ((24, 3), (29, 8), (24, 13), (19, 8))], fill=BLANC)
        x += 32 * echelle
