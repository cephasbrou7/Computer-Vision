"""Module 5c : étiquette discrète au-dessus du joueur et cercle fin à ses pieds."""

from __future__ import annotations

import cv2
import numpy as np
from PIL import Image, ImageDraw

from .bandeau import BLANC, ENCRE, ORANGE, Calque, police
from .cible import Etat, Position
from .geometrie import lisser

COULEUR = (0, 127, 247)    # orange, en BGR
AMBRE = "#FFB000"
PROLONGATION_S = 0.4       # « à vérifier » reste affiché un peu avant et après le doute, sans clignoter
RELEVE_MAXIMALE = 4        # en hauteurs d'étiquette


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


def images_douteuses(positions: list[Position], ips: float) -> np.ndarray:
    """Images où l'étiquette signale que le suivi est à vérifier."""
    doute = np.array([p.etat in (Etat.DOUTE, Etat.MASQUE) for p in positions], dtype=int)
    rayon = round(PROLONGATION_S * ips)
    return np.convolve(np.pad(doute, rayon), np.ones(2 * rayon + 1, dtype=int), mode="valid") > 0


def _dessiner(texte: str, hauteur_video: int, douteux: bool) -> Image.Image:
    echelle = hauteur_video / 720
    fonte, marge = police("Anton-Regular", 17 * echelle), 11 * echelle
    haut, filet = round(32 * echelle), max(2, round(4 * echelle))
    largeur = round(fonte.getlength(texte) + 2 * marge)
    mention = "à vérifier"
    total = largeur + (round(fonte.getlength(mention) + 2 * marge) if douteux else 0)
    image = Image.new("RGBA", (total, haut), BLANC)
    crayon = ImageDraw.Draw(image)
    base = (haut - filet) / 2 + 6.5 * echelle
    crayon.text((marge, base), texte, font=fonte, fill=ENCRE, anchor="ls")
    crayon.rectangle((0, haut - filet, largeur, haut), fill=ORANGE)
    if douteux:
        crayon.rectangle((largeur, 0, total, haut), fill=AMBRE)
        crayon.text((largeur + marge, base), mention, font=fonte, fill=ENCRE, anchor="ls")
    return image


class Etiquette:
    """Petite étiquette reliée à la tête par un trait fin. Les textes ne sont dessinés qu'une fois."""

    def __init__(self, texte: str, hauteur_video: int) -> None:
        self._simple = Calque(_dessiner(texte, hauteur_video, douteux=False))
        self._douteux = Calque(_dessiner(texte, hauteur_video, douteux=True))
        self.ecart = round(hauteur_video / 40)  # entre la tête et l'étiquette

    def hauteur_libre(self, boite: np.ndarray, voisines: np.ndarray) -> float:
        """De combien relever l'étiquette pour ne cacher aucun autre joueur (0 si ce n'est pas possible)."""
        # La version la plus large, pour que l'étiquette ne bouge pas quand le doute apparaît.
        hauteur, largeur = self._douteux.hauteur, self._douteux.largeur
        milieu, bas = (boite[0] + boite[2]) / 2, boite[1] - self.ecart
        dans_la_colonne = voisines[(voisines[:, 0] < milieu + largeur / 2) & (voisines[:, 2] > milieu - largeur / 2)]
        for levee in np.arange(0, RELEVE_MAXIMALE * hauteur + 1, hauteur / 2):
            genes = (dans_la_colonne[:, 1] < bas - levee) & (dans_la_colonne[:, 3] > bas - levee - hauteur)
            if not genes.any():
                return float(levee)
        return 0.0

    def dessiner(
        self, vue: np.ndarray, boite: np.ndarray, joueur: np.ndarray, levee: float = 0.0, douteux: bool = False,
    ) -> None:
        """Dessine sur `vue`. `joueur` (0 à 255) indique où est sa silhouette : le cercle passe derrière."""
        x1, y1, x2, y2 = boite
        self._cercle(vue, ((x1 + x2) / 2, y2), 0.28 * (y2 - y1), joueur)
        calque = self._douteux if douteux else self._simple
        hauteur, largeur = calque.hauteur, calque.largeur
        # L'étiquette reste entière dans l'image, même si le joueur est au bord.
        x = int(np.clip((x1 + x2 - largeur) / 2, 0, vue.shape[1] - largeur))
        y = int(np.clip(y1 - self.ecart - levee - hauteur, 0, vue.shape[0] - hauteur))
        milieu, tete = round((x1 + x2) / 2), round(y1) - 4
        if tete > y + hauteur:
            cv2.line(vue, (milieu, y + hauteur), (milieu, tete), COULEUR, 2, cv2.LINE_AA)
        calque.poser(vue, x, y)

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
