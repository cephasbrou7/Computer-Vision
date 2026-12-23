"""Prépare un match pour la vitrine en ligne (dossier vitrine/).

La vitrine laisse cocher les éléments à afficher sans rien recalculer. Il lui faut donc :
- isole.mp4 : la vidéo isolée, sans habillage ;
- origine.mp4 : le même passage avant traitement ;
- images.webp : les dessins de l'habillage, faits par les mêmes modules que la vidéo finale ;
- vignette.webp : une petite image pour choisir ce match ;
- masque.webp : la silhouette du joueur, pour que les cercles passent derrière lui ;
- donnees.json : la place de chaque élément, image par image, avec les bandes et les moments du joueur.

Exemple : python scripts/exporter_vitrine.py configs/rugby.yaml --nom rugby
"""

from __future__ import annotations

import argparse
import itertools
import json
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from suivi_joueur import cible, config, contour, journal, rendu, silhouette, video  # noqa: E402
from suivi_joueur.__main__ import _identites, _nb_images, _pistes, _trou_max, _verifier_contacts  # noqa: E402
from suivi_joueur.bandeau import Calque, Presentation, place  # noqa: E402
from suivi_joueur.cible import Position  # noqa: E402
from suivi_joueur.config import Affichage  # noqa: E402
from suivi_joueur.etiquette import (  # noqa: E402
    GLISSEMENT_S, Etiquette, boites_entieres, boites_lissees, boites_voisines, pieds_caches,
)
from suivi_joueur.panneau import Bilan, Direct, Frise  # noqa: E402
from suivi_joueur.stats import Stats, calculer  # noqa: E402

REDUCTION = 2          # le masque est flou : la moitié de la définition suffit
LARGEUR_PLANCHE = 2048
MOMENT_MIN_S = 0.5     # plus court, on n'a pas le temps de voir
SEUL_MIN_S = 3.0       # être seul est courant : seuls les longs passages comptent
BORD = 160             # vignette : distance minimale du joueur au bord, en pixels
TROU_S = 0.5           # une coupure plus courte ne sépare pas deux moments


class Planche:
    """Grande image où les petits dessins sont rangés en lignes. Chacun garde un numéro."""

    def __init__(self) -> None:
        self.dessins: list[np.ndarray] = []
        self._numeros: dict[int, tuple[Calque, int]] = {}  # garder le calque évite qu'un autre reprenne son numéro

    def ajouter(self, dessin: np.ndarray) -> int:
        self.dessins.append(dessin)
        return len(self.dessins) - 1

    def calque(self, calque: Calque) -> int:
        if id(calque) not in self._numeros:
            pixels = np.dstack([calque.couleurs[:, :, ::-1], calque.opacite * 255])
            self._numeros[id(calque)] = calque, self.ajouter(np.rint(pixels).astype(np.uint8))
        return self._numeros[id(calque)][1]

    def ecrire(self, chemin: Path) -> list[list[int]]:
        """Écrit la planche et renvoie [x, y, largeur, hauteur] pour chaque dessin."""
        places, x, y, haut = [], 0, 0, 0
        for dessin in self.dessins:
            h, l = dessin.shape[:2]
            if x + l > LARGEUR_PLANCHE:
                x, y, haut = 0, y + haut + 1, 0
            places.append([x, y, l, h])
            x, haut = x + l + 1, max(haut, h)
        planche = np.zeros((y + haut, LARGEUR_PLANCHE, 4), np.uint8)
        for dessin, (x, y, l, h) in zip(self.dessins, places):
            planche[y:y + h, x:x + l] = dessin
        Image.fromarray(planche).save(chemin, lossless=True, quality=90)
        return places


def suivre(reglages: config.Config) -> tuple[np.ndarray, list[Position]]:
    """Mêmes étapes que « lancer », jusqu'à la position du joueur."""
    pistes = _pistes(reglages)
    designees = [cible.designer(pistes, *point) for point in reglages.cible.points]
    pistes, identites = _verifier_contacts(reglages, pistes, _identites(reglages, pistes), designees)
    designees = [cible.designer(pistes, *point) for point in reglages.cible.points]
    pistes, du_joueur = cible.reprendre(pistes, identites, designees)
    positions = cible.trajectoire(
        pistes, du_joueur, _nb_images(reglages), _trou_max(reglages), video.infos(reglages.video).cadre)
    journal.ecrire(reglages.sortie / "journal.csv", positions, video.infos(reglages.video).ips)
    return pistes, positions


def exporter(reglages: config.Config, dossier: Path, temoin: bool) -> None:
    dossier.mkdir(parents=True, exist_ok=True)
    pistes, positions = suivre(reglages)
    infos, r, joueur = video.infos(reglages.video), reglages.rendu, reglages.joueur
    voisines = boites_voisines(pistes, positions)
    contours = [s for _, s in silhouette.silhouettes(reglages.video, positions, contour.Contoureur(reglages.contour.modele))]

    def images():
        return zip(video.lire(reglages.video), contours)

    brute = reglages.sortie / "isole_brut.mp4"
    rendu.rendre(images(), positions, infos, brute, r)
    _compresser(brute, dossier / "isole.mp4", f"scale={r.largeur}:{r.hauteur}", 25)
    _compresser(reglages.video, dossier / "origine.mp4", f"scale=-2:{r.hauteur}", 29)
    if temoin:  # la vidéo habituelle, avec tous les éléments, pour comparer
        tout = Affichage(**{cle: True for cle in vars(Affichage())})
        rendu.rendre(images(), positions, infos, reglages.sortie / "temoin.mp4", r, voisines, joueur, tout)

    donnees = _habillage(reglages, positions, voisines, infos, contours, dossier)
    (dossier / "donnees.json").write_text(json.dumps(donnees, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    _vignette(dossier, donnees)


def _vignette(dossier: Path, donnees: dict) -> None:
    """Image nette la plus proche du milieu, coupée autour du joueur."""
    doute = {rang for debut, fin, _ in donnees["bandes"]["douteuse"] for rang in range(debut, fin)}
    nettes = [rang for rang, pieds in enumerate(donnees["sol"]) if pieds and rang not in doute]
    entieres = [rang for rang in nettes if BORD < donnees["sol"][rang][0] < donnees["largeur"] - BORD]  # pas à moitié sorti
    choisie = min(entieres or nettes, key=lambda rang: abs(rang - donnees["images"] / 2))
    x, y, taille = donnees["sol"][choisie]
    largeur, hauteur = 800, 400
    gauche = int(np.clip(x - largeur / 2, 0, donnees["largeur"] - largeur))
    haut = int(np.clip(y - taille / 2 - hauteur / 2, 0, donnees["hauteur"] - hauteur))
    lecteur = cv2.VideoCapture(str(dossier / "isole.mp4"))
    lecteur.set(cv2.CAP_PROP_POS_FRAMES, choisie)
    vue = lecteur.read()[1][haut:haut + hauteur, gauche:gauche + largeur, ::-1]
    lecteur.release()
    Image.fromarray(vue).resize((640, 320), Image.LANCZOS).save(dossier / "vignette.webp", quality=82)


def _compresser(source: Path, sortie: Path, filtre: str, crf: int) -> None:
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(source), "-an", "-vf", filtre, "-c:v", "libx264", "-crf", str(crf), "-preset", "slow",
         "-bf", "0", "-g", "25", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(sortie)], check=True)


def _habillage(reglages: config.Config, positions: list[Position], voisines: list[np.ndarray], infos: video.InfosVideo,
               contours: list, dossier: Path) -> dict:
    """Reprend les calculs de `rendu.rendre`, mais garde la place de chaque élément au lieu de le dessiner."""
    r, joueur = reglages.rendu, reglages.joueur
    dimensions, nb = (r.largeur, r.hauteur), len(positions)
    vide = np.zeros((r.hauteur, r.largeur, 1), np.uint8)
    cadrage = rendu.cadres(positions, infos, r)
    stats = calculer(positions, voisines, infos.ips)
    etiquette = Etiquette(joueur.etiquette, r.hauteur)
    boites = boites_lissees(positions, r.lissage_s * infos.ips / 6)
    entieres = boites_entieres(boites, stats.douteuse | pieds_caches(boites, voisines), infos.ips, GLISSEMENT_S)
    levees = rendu._levees(etiquette, boites, voisines, cadrage, r, infos.ips)
    echelles = r.largeur / cadrage[:, 2]

    def dans_la_vue(boite, rang):
        return (boite - np.tile(cadrage[rang, :2], 2)) * echelles[rang]

    vues = [None if b is None else dans_la_vue(b, rang) for rang, b in enumerate(boites)]
    planche, masques = Planche(), Planche()

    noms, sol, zone, masque = [], [], [], []
    for rang in range(nb):
        if vues[rang] is None:
            noms.append(None), sol.append(None), zone.append([]), masque.append(None)
            continue
        noms.append(_place_etiquette(etiquette, planche, vues[rang], levees[rang], stats.douteuse[rang], dimensions))
        sol.append(_pieds(dans_la_vue(entieres[rang], rang)))
        zone.append([_pieds(dans_la_vue(autre, rang)) for autre in stats.proches[rang]])
        masque.append(_masque(contours[rang], cadrage[rang], echelles[rang], dimensions, masques))

    presentation = Presentation(joueur, nb, infos.ips, *dimensions)
    bilan, frise = Bilan(joueur, stats, vues, *dimensions), Frise(stats, *dimensions)
    return {
        "ips": infos.ips, "images": nb, "largeur": r.largeur, "hauteur": r.hauteur, "reduction": REDUCTION,
        "elements": [{"cle": cle, "texte": f.metadata["texte"], "aide": f.metadata["aide"], "actif": f.default}
                     for cle, f in Affichage.__dataclass_fields__.items()],
        "etiquette": noms, "filet": [etiquette._simple.largeur, max(2, round(r.hauteur / 180))], "sol": sol, "zone": zone, "masque": masque,
        "frise": {"barre": planche.calque(frise._barre), "repere": planche.calque(frise._repere)},
        "bandeau": {"dessin": planche.calque(presentation._calque), "duree": presentation.duree, "mouvement": presentation._mouvement,
                    "place": place(vide, presentation._calque, joueur.coin, presentation._marge)},
        "bilan": {"dessin": planche.calque(bilan._calque), "debut": bilan.debut, "mouvement": bilan._mouvement,
                  "place": bilan._position},
        "direct": _panneaux(joueur, stats, vues, dimensions, planche, vide),
        "joueur": {"numero": str(joueur.numero), "equipe": joueur.equipe, "competition": joueur.competition},
        "bandes": bandes(stats), "moments": moments(stats, reglages.cible.rappels),
        "stats": {"visible": stats.visible_s, "total": stats.total_s, "a_verifier": stats.douteuse_s, "passages": len(stats.passages)},
        "dessins": planche.ecrire(dossier / "images.webp"), "masques": masques.ecrire(dossier / "masque.webp"),
    }


def bandes(stats: Stats) -> dict[str, list[list[int]]]:
    """Les trois bandes sous la vidéo. Chaque morceau : [début, fin exclue, valeur]."""
    niveaux = np.array([stats.niveau(rang) if vu else -1 for rang, vu in enumerate(stats.visible)])
    return {"visible": [m for m in _morceaux(stats.visible) if m[2]], "douteuse": [m for m in _morceaux(stats.douteuse) if m[2]],
            "autour": [m for m in _morceaux(niveaux) if m[2] >= 0]}


def moments(stats: Stats, rappels: Sequence = ()) -> list[dict]:
    """Passages où aller directement, dans l'ordre de la vidéo. Un rappel est un clic qui redonne le joueur."""
    niveaux = np.array([stats.niveau(rang) if vu else -1 for rang, vu in enumerate(stats.visible)])
    trouves = [{"genre": "redonne", "debut": int(image), "fin": min(len(niveaux), int(image) + round(stats.ips))} for image, _, _ in rappels]
    for genre, dedans, minimum in (("verifier", stats.douteuse, 0.0), ("entoure", niveaux == 2, MOMENT_MIN_S),
                                   ("seul", niveaux == 0, SEUL_MIN_S), ("absent", ~stats.visible, 0.0)):
        for debut, fin in _reunir(dedans, round(TROU_S * stats.ips)):
            if fin - debut >= minimum * stats.ips:
                trouves.append({"genre": genre, "debut": debut, "fin": fin})
    return sorted(trouves, key=lambda moment: (moment["debut"], moment["fin"]))


def _morceaux(valeurs: np.ndarray) -> list[list[int]]:
    bords = [0, *(np.flatnonzero(np.diff(valeurs.astype(int))) + 1).tolist(), len(valeurs)]
    return [[debut, fin, int(valeurs[debut])] for debut, fin in zip(bords, bords[1:])]


def _reunir(dedans: np.ndarray, trou: int) -> list[tuple[int, int]]:
    """Suites d'images vraies, en ignorant les coupures d'au plus `trou` images."""
    suites: list[tuple[int, int]] = []
    for debut, fin, vrai in _morceaux(dedans):
        if vrai and suites and debut - suites[-1][1] <= trou:
            suites[-1] = suites[-1][0], fin
        elif vrai:
            suites.append((debut, fin))
    return suites


def _pieds(boite: np.ndarray) -> list[int]:
    """Milieu des pieds et hauteur du joueur : tout ce qu'il faut pour tracer un cercle au sol."""
    x1, y1, x2, y2 = boite
    return [round((x1 + x2) / 2), round(y2), round(y2 - y1)]


def _place_etiquette(etiquette: Etiquette, planche: Planche, boite: np.ndarray, levee: float, douteux: bool,
                     dimensions: tuple[int, int]) -> list[int]:
    """[dessin, x, y, milieu du trait, bas du trait], avec les règles de `Etiquette.dessiner`."""
    calque = etiquette._douteux if douteux else etiquette._simple
    x1, y1, x2, _ = boite
    x = int(np.clip((x1 + x2 - calque.largeur) / 2, 0, dimensions[0] - calque.largeur))
    y = int(np.clip(y1 - etiquette.ecart - levee - calque.hauteur, 0, dimensions[1] - calque.hauteur))
    return [planche.calque(calque), x, y, round((x1 + x2) / 2), round(y1) - 4]


def _masque(contour_joueur, cadre: np.ndarray, echelle: float, dimensions: tuple[int, int], masques: Planche) -> list[int] | None:
    """Range la silhouette dans la planche. Renvoie [dessin, x, y]."""
    if contour_joueur is None:
        return None
    lumiere = rendu._lumiere_silhouette(contour_joueur, tuple(cadre[:2]), echelle, dimensions)
    lumiere = cv2.resize(lumiere, None, fx=1 / REDUCTION, fy=1 / REDUCTION, interpolation=cv2.INTER_AREA)
    x, y, l, h = cv2.boundingRect((lumiere > 8).astype(np.uint8))
    if not l:
        return None
    dessin = np.zeros((h, l, 4), np.uint8)
    dessin[:, :, 3] = lumiere[y:y + h, x:x + l]
    return [masques.ajouter(dessin), x * REDUCTION, y * REDUCTION]


def _panneaux(joueur, stats, vues: list, dimensions: tuple[int, int], planche: Planche, vide: np.ndarray) -> dict:
    """Panneau en direct pour chaque choix de ses trois éléments. La clé « 101 » : temps, sans voisins, avec absences."""
    panneaux = {}
    for temps, autour, absences in itertools.product((False, True), repeat=3):
        if not (temps or autour or absences):
            continue
        choix = Affichage(temps_ecran=temps, joueurs_autour=autour, reapparitions=absences)
        panneau = Direct(joueur, choix, stats, vues, (0.0, float(len(vues))), *dimensions)
        dessins, endroit = [], [0, 0]
        for rang in range(len(vues)):
            contenu = panneau.contenu(rang)
            calque = None if contenu is None else panneau._image(contenu)
            dessins.append(-1 if calque is None else planche.calque(calque))
            if calque is not None:
                endroit = place(vide, calque, joueur.coin, panneau._marge)
        panneaux[f"{temps:d}{autour:d}{absences:d}"] = {
            "dessins": dessins, "forces": [round(float(f), 2) for f in panneau._forces], "place": endroit, "mouvement": panneau._mouvement}
    return panneaux


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("configuration", type=Path)
    analyseur.add_argument("--nom", required=True, help="nom du dossier dans vitrine/matchs/")
    analyseur.add_argument("--temoin", action="store_true", help="écrit aussi la vidéo complète, pour comparer")
    arguments = analyseur.parse_args()
    exporter(config.charger(arguments.configuration), RACINE / "vitrine/matchs" / arguments.nom, arguments.temoin)


if __name__ == "__main__":
    main()
