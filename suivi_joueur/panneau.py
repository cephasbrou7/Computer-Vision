"""Module 5f : statistiques à l'écran. Panneau en direct, frise de présence et bilan de fin.

Comme la présentation, tout est posé sur l'image, dans les mêmes couleurs.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw

from .bandeau import BLANC, ENCRE, MARGE, MOUVEMENT_S, ORANGE, VERT, VERT_TEXTE, Calque, motif, place, police, progression
from .config import Affichage, Joueur
from .etiquette import AMBRE
from .geometrie import lisser
from .stats import Stats

FINESSE = 2           # dessiné plus grand puis réduit, pour des bords nets
GRIS = "#D5DAD7"
RETOUR_S = 2.0        # durée de « retrouvé »
BILAN_S = 4.0
PLACE_ETIQUETTE = 56  # hauteur occupée par l'étiquette au-dessus du joueur
EFFACEMENT = 0.12     # opacité du panneau quand le joueur passe derrière
NIVEAUX = ("aucun", "1 ou 2", "3 ou plus")
COULEURS_NIVEAUX = (GRIS, "#7CC9A5", VERT)


def _secondes(valeur: float) -> str:
    return f"{valeur:.1f}".replace(".", ",") + " s"


def _calque(largeur: float, hauteur: float, echelle: float, dessiner: Callable[[ImageDraw.ImageDraw, float], None]) -> Calque:
    """Crée un calque. `dessiner` reçoit le crayon et l'échelle à appliquer à ses coordonnées."""
    grand = echelle * FINESSE
    image = Image.new("RGBA", (round(largeur * echelle) * FINESSE, round(hauteur * echelle) * FINESSE), BLANC)
    dessiner(ImageDraw.Draw(image), grand)
    return Calque(image.reduce(FINESSE))


def _numero(crayon: ImageDraw.ImageDraw, numero: int | str, cote: float, hauteur: float, e: float) -> None:
    crayon.rectangle((0, 0, cote * e - 1, hauteur * e), fill=ORANGE)
    crayon.text((cote * e / 2, hauteur * e / 2), str(numero), font=police("Anton-Regular", 0.54 * cote * e), fill=BLANC, anchor="mm")


def _texte(crayon: ImageDraw.ImageDraw, x: float, y: float, texte: str, taille: float, e: float,
           couleur: str = VERT_TEXTE, nom: str = "BarlowCondensed-SemiBold", ancre: str = "ls") -> None:
    crayon.text((x * e, y * e), texte, font=police(nom, taille * e), fill=couleur, anchor=ancre)


def passe_derriere(boites: list[np.ndarray | None], x: float, y: float, largeur: float, hauteur: float) -> np.ndarray:
    """Images où le joueur suivi serait caché par un rectangle posé en (x, y)."""
    return np.array([b is not None and b[0] < x + largeur and b[2] > x and b[1] < y + hauteur and b[3] > y for b in boites], bool)


class Direct:
    """Petit panneau pendant le jeu : temps à l'écran et joueurs autour, ou absence du joueur."""

    HAUTEUR, COTE, TEMPS, AUTOUR = 60, 60, 104, 192

    def __init__(
        self, joueur: Joueur, affichage: Affichage, stats: Stats, boites: list[np.ndarray | None],
        periode: tuple[float, float], largeur: int, hauteur: int,
    ) -> None:
        self._numero, self._coin, self._stats = joueur.numero, joueur.coin, stats
        self._temps = affichage.temps_ecran
        self._autour = affichage.joueurs_autour and stats.autour is not None
        self._absences = affichage.reapparitions
        self._debut, self._fin = periode
        self._echelle = hauteur / 720
        self._marge = round(MARGE * self._echelle)
        self._mouvement = max(1.0, MOUVEMENT_S * stats.ips)
        self._cote = self.COTE if joueur.numero != "" else 0
        # Largeur constante : le panneau ne change pas de taille pendant le jeu.
        self._largeur = self._cote + max(self.TEMPS * self._temps + self.AUTOUR * self._autour, 150 if self._absences else 0)
        self._image = lru_cache(maxsize=64)(self._dessiner)
        self._forces = self._effacements(boites, largeur, hauteur)

    def _effacements(self, boites: list[np.ndarray | None], largeur: int, hauteur: int) -> np.ndarray:
        """Opacité à chaque image : le panneau s'efface quand le joueur suivi passe derrière."""
        l, h = self._largeur * self._echelle, self.HAUTEUR * self._echelle
        x = largeur - self._marge - l if self._coin == "bas_droite" else self._marge
        derriere = passe_derriere(boites, x, hauteur - self._marge - h, l, h)
        # Élargi avant le lissage : l'effacement est complet avant l'arrivée du joueur.
        rayon = round(0.3 * self._stats.ips)
        elargi = np.convolve(np.pad(derriere.astype(float), rayon), np.ones(2 * rayon + 1), mode="valid") > 0
        return 1 - (1 - EFFACEMENT) * lisser(elargi.astype(float), 0.1 * self._stats.ips)

    def contenu(self, rang: int) -> tuple | None:
        """Ce que le panneau montre à cette image, ou None s'il n'y a rien à dire."""
        stats = self._stats
        if self._absences:
            avant = [p for p in stats.passages if p.debut <= rang]
            if not stats.visible[rang] and avant:
                return "absent", int((rang - avant[-1].fin) / stats.ips)
            if len(avant) > 1 and rang - avant[-1].debut < RETOUR_S * stats.ips:
                return "retour", (avant[-1].debut - avant[-2].fin) / stats.ips
        if not self._temps and not self._autour:
            return None
        temps = int(stats.temps_visible(rang)) if self._temps else None
        return "present", temps, stats.niveau(rang) if self._autour and stats.visible[rang] else None

    def poser(self, vue: np.ndarray, rang: int) -> None:
        contenu = self.contenu(rang) if self._debut <= rang < self._fin else None
        if contenu is None:
            return
        calque = self._image(contenu)
        part = progression(min(rang + 1 - self._debut, self._fin - rang) / self._mouvement)
        calque.poser(vue, *place(vue, calque, self._coin, self._marge), force=self._forces[rang], visible=part)

    def _dessiner(self, contenu: tuple) -> Calque:
        def dessiner(crayon: ImageDraw.ImageDraw, e: float) -> None:
            genre, *valeurs = contenu
            gauche = self._cote
            if genre == "present":
                if self._temps:
                    _texte(crayon, gauche + 14, 21, "À L'ÉCRAN", 17, e)
                    _texte(crayon, gauche + 14, 50, f"{valeurs[0]} s", 25, e, ENCRE, "Anton-Regular")
                    gauche += self.TEMPS
                if self._autour:
                    if self._temps:
                        crayon.rectangle(((gauche - 1) * e, 12 * e, gauche * e, 48 * e), fill=GRIS)
                    _texte(crayon, gauche + 14, 21, "AUTOUR DE LUI", 17, e)
                    self._jauge(crayon, gauche + 14, valeurs[1], e)
            else:
                fond = ENCRE if genre == "absent" else VERT
                crayon.rectangle((gauche * e, 0, self._largeur * e, self.HAUTEUR * e), fill=fond)
                titre, texte = (("HORS DE VUE", f"depuis {valeurs[0]} s" if valeurs[0] else "à l'instant") if genre == "absent"
                                else ("RETROUVÉ", f"après {_secondes(valeurs[0])}"))
                _texte(crayon, gauche + 14, 21, titre, 17, e, BLANC)
                _texte(crayon, gauche + 14, 50, texte, 25, e, BLANC, "Anton-Regular")
            if self._cote:
                _numero(crayon, self._numero, self._cote, self.HAUTEUR, e)
        return _calque(self._largeur, self.HAUTEUR, self._echelle, dessiner)

    @staticmethod
    def _jauge(crayon: ImageDraw.ImageDraw, x: float, niveau: int | None, e: float) -> None:
        for cran in range(2):
            plein = niveau is not None and cran < niveau
            haut = 41 - 7 * cran
            crayon.rectangle(((x + 12 * cran) * e, haut * e, (x + 12 * cran + 8) * e, 49 * e), fill=VERT if plein else GRIS)
        _texte(crayon, x + 30, 48, "—" if niveau is None else NIVEAUX[niveau] + (" joueur" if niveau == 0 else " joueurs" if niveau == 1 else ""), 21, e, ENCRE)


def _tracer_presence(crayon: ImageDraw.ImageDraw, stats: Stats, x: int, y: float, largeur: int, bas: float) -> None:
    """Une colonne de pixels par instant : vert s'il est vu, ambre à vérifier, rien hors de vue."""
    total = len(stats.visible)
    for colonne in range(largeur):
        # Au moins une image par colonne : un doute très court reste ainsi visible.
        debut = colonne * total // largeur
        images = np.s_[debut:max(debut + 1, (colonne + 1) * total // largeur)]
        if stats.visible[images].any():
            couleur = AMBRE if stats.douteuse[images].any() else VERT
            crayon.rectangle((x + colonne, y, x + colonne, bas), fill=couleur)


class Frise:
    """Ligne de temps au bas de l'image, avec un losange à l'instant présent."""

    HAUTEUR = 8

    def __init__(self, stats: Stats, largeur: int, hauteur: int) -> None:
        echelle = hauteur / 720
        self._total = len(stats.visible)
        haut = max(2, round(self.HAUTEUR * echelle))
        fond = Image.new("RGBA", (largeur, haut), ENCRE)
        _tracer_presence(ImageDraw.Draw(fond), stats, 0, 0, largeur, haut)
        self._barre = Calque(fond)

        def losange(crayon: ImageDraw.ImageDraw, e: float) -> None:
            crayon.polygon([(9 * e, 0), (18 * e, 9 * e), (9 * e, 18 * e), (0, 9 * e)], fill=ENCRE)
            crayon.polygon([(9 * e, 3 * e), (15 * e, 9 * e), (9 * e, 15 * e), (3 * e, 9 * e)], fill=BLANC)
        self._repere = _calque(18, 18, echelle, losange)
        self._repere.opacite *= _masque_losange(*self._repere.opacite.shape[:2])

    def poser(self, vue: np.ndarray, rang: int) -> None:
        y = vue.shape[0] - self._barre.hauteur
        # La suite de la vidéo est déjà visible, mais estompée.
        self._barre.poser(vue, 0, y, force=0.4)
        part = (rang + 1) / self._total
        self._barre.poser(vue, 0, y, visible=part)
        x = int(np.clip(part * vue.shape[1] - self._repere.largeur / 2, 0, vue.shape[1] - self._repere.largeur))
        self._repere.poser(vue, x, vue.shape[0] - self._repere.hauteur)


def _masque_losange(hauteur: int, largeur: int) -> np.ndarray:
    y, x = np.mgrid[:hauteur, :largeur]
    distance = abs(x + 0.5 - largeur / 2) + abs(y + 0.5 - hauteur / 2)
    return np.clip(largeur / 2 - distance + 0.5, 0, 1)[:, :, None].astype(np.float32)


class Bilan:
    """Résumé affiché pendant les dernières secondes."""

    LARGEUR, HAUTEUR, COTE = 600, 196, 84

    def __init__(self, joueur: Joueur, stats: Stats, boites: list[np.ndarray | None], largeur: int, hauteur: int) -> None:
        total = len(stats.visible)
        self.debut = total - min(BILAN_S * stats.ips, total / 3)
        self._mouvement = max(1.0, MOUVEMENT_S * stats.ips)
        self._joueur, self._stats = joueur, stats
        echelle = min(hauteur / 720, (largeur - 2 * MARGE * hauteur / 720) / self.LARGEUR)
        self._marge = round(MARGE * hauteur / 720)
        autour = stats.autour is not None and bool(stats.visible.any())
        self._calque = _calque(self.LARGEUR, self.HAUTEUR if autour else self.HAUTEUR - 42, echelle,
                               lambda crayon, e: self._dessiner(crayon, e, autour))
        l, h = self._calque.largeur, self._calque.hauteur
        x = largeur - self._marge - l if joueur.coin == "bas_droite" else self._marge
        haut, bas = self._marge, hauteur - self._marge - h
        # Le bilan monte en haut de l'image s'il cachait le joueur en bas, sauf si c'est pire.
        fin = [None if b is None else b - np.array([0, PLACE_ETIQUETTE * echelle, 0, 0]) for b in boites[int(self.debut):]]
        self._position = x, haut if passe_derriere(fin, x, haut, l, h).sum() < passe_derriere(fin, x, bas, l, h).sum() else bas

    def poser(self, vue: np.ndarray, rang: int) -> None:
        if rang >= self.debut:
            # Pas de repli : le bilan reste affiché jusqu'à la dernière image.
            part = progression((rang + 1 - self.debut) / self._mouvement)
            self._calque.poser(vue, *self._position, visible=part)

    def _dessiner(self, crayon: ImageDraw.ImageDraw, e: float, autour: bool) -> None:
        stats, gauche = self._stats, 0
        if self._joueur.numero != "":
            _numero(crayon, self._joueur.numero, self.COTE, self.COTE, e)
            gauche = self.COTE
        passages, plus_long = len(stats.passages), stats.plus_long
        chiffres = [
            (_secondes(stats.visible_s), f"à l'écran sur {stats.total_s:.0f} s", 168),
            (str(passages), "passages" if passages > 1 else "passage", 96),
        ]
        if passages > 1:
            chiffres.append((_secondes((plus_long.fin - plus_long.debut) / stats.ips), "le plus long", 118))
        chiffres.append((_secondes(stats.douteuse_s), "à vérifier", 0))
        x = gauche + 20
        for valeur, legende, pas in chiffres:
            _texte(crayon, x, 44, valeur, 33, e, ENCRE, "Anton-Regular")
            _texte(crayon, x, 70, legende, 21, e)
            x += pas
        self._presence(crayon, 98, e)
        if autour:
            self._niveaux(crayon, 140, e)
        bas = self.HAUTEUR if autour else self.HAUTEUR - 42
        motif(crayon, 0, round(self.LARGEUR * e), round(bas * e), 0.75 * e)

    def _presence(self, crayon: ImageDraw.ImageDraw, y: float, e: float) -> None:
        _texte(crayon, 20, y + 17, "PRÉSENCE", 19, e)
        x1, x2 = round(132 * e), round((self.LARGEUR - 20) * e)
        crayon.rectangle((x1, y * e, x2, (y + 14) * e), fill=GRIS)
        _tracer_presence(crayon, self._stats, x1, y * e, x2 - x1 + 1, (y + 14) * e)
        self._legende(crayon, y, e, ((VERT, "vu"), (AMBRE, "à vérifier"), (GRIS, "hors de vue")))

    @staticmethod
    def _legende(crayon: ImageDraw.ImageDraw, y: float, e: float, entrees: tuple[tuple[str, str], ...]) -> None:
        x = 132
        for couleur, legende in entrees:
            crayon.rectangle((x * e, (y + 22) * e, (x + 10) * e, (y + 32) * e), fill=couleur)
            _texte(crayon, x + 15, y + 33, legende, 17, e, ENCRE)
            x += 27 + police("BarlowCondensed-SemiBold", 17 * e).getlength(legende) / e

    def _niveaux(self, crayon: ImageDraw.ImageDraw, y: float, e: float) -> None:
        _texte(crayon, 20, y + 17, "AUTOUR DE LUI", 19, e)
        x, largeur = 132.0, self.LARGEUR - 152
        parts = self._stats.parts_niveaux
        for part, couleur in zip(parts, COULEURS_NIVEAUX):
            crayon.rectangle((x * e, y * e, (x + part * largeur) * e, (y + 14) * e), fill=couleur)
            x += part * largeur
        self._legende(crayon, y, e, tuple(
            (couleur, f"{nom} : {part:.0%}".replace("%", " %")) for couleur, nom, part in zip(COULEURS_NIVEAUX, NIVEAUX, parts)))
