"""Crée les figures du rapport dans docs/figures/. Demande Playwright, Chromium et les vidéos produites dans sorties/.

Les images viennent des extraits libres du dossier vitrine/matchs. Les scores viennent de banc/resultats/actuel.csv.
"""

from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path
from statistics import mean

import cv2
import numpy as np
from playwright.sync_api import sync_playwright

RACINE = Path(__file__).resolve().parent.parent
FIGURES = RACINE / "docs" / "figures"
SPORTS = {"football": 150, "basketball": 100, "handball": 140, "rugby": 180}  # image montrée
PERTE = 330, 358, 370  # rugby : avant le contact, pendant, après
ORANGE = 0, 127, 247  # BVR


def main() -> None:
    FIGURES.mkdir(exist_ok=True)
    isolation()
    perte()
    scores()


def isolation() -> None:
    """Pour chaque sport, l'image du match à gauche et la même image de la vidéo produite à droite."""
    cases = []
    for sport, numero in SPORTS.items():
        original = _image(RACINE / "vitrine/matchs" / sport / "origine.mp4", numero)
        _cadre(original, _journal(sport)[numero])
        produite = _image(RACINE / "sorties" / sport / "joueur_isole.mp4", numero)
        cases.append(np.hstack([_tenir(original, 800, 450), np.full((450, 10, 3), 255, np.uint8), _tenir(produite, 800, 450)]))
        cases.append(np.full((10, 1610, 3), 255, np.uint8))
    _ecrire("isolation.jpg", np.vstack(cases[:-1]))


def perte() -> None:
    """Le n° 12 du rugby pendant le contact où il est perdu."""
    journal, video = _journal("rugby"), RACINE / "vitrine/matchs/rugby/origine.mp4"
    vues = []
    centre = None
    for numero in PERTE:
        image, boite = _image(video, numero), journal[numero]
        if boite is not None:
            centre = (boite[:2] + boite[2:]) / 2
            _cadre(image, boite)
        x, y = (int(np.clip(c - d, 0, taille - 2 * d)) for c, d, taille in zip(centre, (130, 120), image.shape[1::-1]))
        vues += [cv2.resize(image[y:y + 240, x:x + 260], None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC), np.full((480, 10, 3), 255, np.uint8)]
    _ecrire("perte_rugby.jpg", np.hstack(vues[:-1]))


def scores() -> None:
    """Un point par passage du banc, et la moyenne de chaque sport."""
    joueurs = defaultdict(lambda: defaultdict(list))
    with (RACINE / "banc/resultats/actuel.csv").open() as fichier:
        for ligne in csv.DictReader(fichier):
            joueurs[ligne["sport"]][ligne["passage"]].append(100 * int(ligne["correctes"]) / int(ligne["images"]))
    x = lambda score: 260 + 9.6 * score  # noqa: E731
    traits = [f'<line x1="{x(s)}" x2="{x(s)}" y1="90" y2="450" stroke="#DDE3DF" stroke-width="2"/>'
              f'<text x="{x(s)}" y="490" text-anchor="middle" fill="#56625B">{s} %</text>' for s in range(0, 101, 25)]
    for rang, sport in enumerate(SPORTS):
        y, passages = 135 + 90 * rang, [mean(notes) for notes in joueurs[sport].values()]
        moyenne = mean(passages)
        traits += [f'<text x="40" y="{y - 2}" font-size="32">{sport.capitalize()}</text>',
                   f'<text x="40" y="{y + 26}" font-size="22" fill="#56625B">{len(passages)} passages</text>']
        traits += [f'<circle cx="{x(note):.0f}" cy="{y}" r="11" fill="#00703F" fill-opacity=".75" stroke="#fff" stroke-width="2"/>' for note in passages]
        traits += [f'<rect x="{x(moyenne) - 3:.0f}" y="{y - 30}" width="6" height="60" fill="#F77F00"/>',
                   f'<text x="1250" y="{y + 11}" font-size="32">{f'{moyenne:.1f}'.replace('.', ',')} %</text>']
    page = f"""<style>@font-face{{font-family:Barlow;src:url(../../suivi_joueur/polices/BarlowCondensed-SemiBold.ttf)}}
body{{margin:0;background:#fff}}</style><svg width="1360" height="520" font-family="Barlow" font-size="24" fill="#17201B">
<circle cx="52" cy="36" r="11" fill="#00703F"/><text x="74" y="44">un passage du banc</text>
<rect x="270" y="16" width="6" height="40" fill="#F77F00"/><text x="290" y="44">moyenne du sport, en images justes</text>{''.join(traits)}</svg>"""
    source = FIGURES / "scores.html"
    source.write_text(page, encoding="utf-8")
    with sync_playwright() as playwright:
        navigateur = playwright.chromium.launch()
        onglet = navigateur.new_page(viewport={"width": 1360, "height": 520}, device_scale_factor=2)
        onglet.goto(source.as_uri())
        onglet.evaluate("document.fonts.ready")
        onglet.screenshot(path=FIGURES / "scores.png")
        navigateur.close()
    source.unlink()


def _journal(sport: str) -> list[np.ndarray | None]:
    with (RACINE / "sorties" / sport / "journal.csv").open() as fichier:
        return [np.array([float(ligne[c]) for c in ("x1", "y1", "x2", "y2")]) if ligne["x1"] else None
                for ligne in csv.DictReader(fichier)]


def _image(video: Path, numero: int) -> np.ndarray:
    lecteur = cv2.VideoCapture(str(video))
    lecteur.set(cv2.CAP_PROP_POS_FRAMES, numero)
    lue, image = lecteur.read()
    if not lue:
        raise FileNotFoundError(f"Image {numero} introuvable dans {video}")
    return image


def _cadre(image: np.ndarray, boite: np.ndarray | None) -> None:
    if boite is not None:
        x1, y1, x2, y2 = boite.astype(int)
        cv2.rectangle(image, (x1 - 6, y1 - 6), (x2 + 6, y2 + 6), ORANGE, 3)


def _tenir(image: np.ndarray, largeur: int, hauteur: int) -> np.ndarray:
    """Réduit l'image entière dans la case, avec des bords noirs si besoin."""
    echelle = min(largeur / image.shape[1], hauteur / image.shape[0])
    petite = cv2.resize(image, None, fx=echelle, fy=echelle, interpolation=cv2.INTER_AREA)
    case = np.zeros((hauteur, largeur, 3), np.uint8)
    y, x = (hauteur - petite.shape[0]) // 2, (largeur - petite.shape[1]) // 2
    case[y:y + petite.shape[0], x:x + petite.shape[1]] = petite
    return case


def _ecrire(nom: str, image: np.ndarray) -> None:
    cv2.imwrite(str(FIGURES / nom), image, [cv2.IMWRITE_JPEG_QUALITY, 85])


if __name__ == "__main__":
    main()
