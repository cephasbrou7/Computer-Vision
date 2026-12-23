"""Compare le suivi d'un match de la vitrine aux positions publiées par TeamTrack.

Chaque image est classée : bon joueur, joueurs superposés, autre joueur, joueur manqué, ou joueur vraiment hors de l'image.
« Superposés » : la boîte suivie est dans celle du joueur, mais aussi près d'une autre. La mesure ne tranche pas, il faut regarder.
Les erreurs sont ajoutées à donnees.json, pour que le site les montre au lieu de les cacher.
Il faut pandas et pyarrow, et le fichier annotations/boxes.parquet de
https://huggingface.co/datasets/trackbench/teamtrack (licence MIT).

Exemple : python scripts/controler_vitrine.py configs/vitrine/football_difficile.yaml --nom football_difficile \\
    --boites donnees/teamtrack/boxes.parquet --sequence F_20200220_1_0270_0300 --joueur 17 --debut 175 --cadre 762 428 3508 502
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from scripts.exporter_vitrine import _reunir  # noqa: E402
from suivi_joueur import config  # noqa: E402
from suivi_joueur.geometrie import iou, part_commune  # noqa: E402

PART_VISIBLE = 0.3   # part de la boîte dans le cadre pour dire que le joueur est à l'image
ERREUR_MIN_S = 0.2   # plus court, c'est un flottement au moment d'un croisement
PART_DEDANS = 0.7    # les boîtes publiées sont larges : celle du suivi tient dedans
BON, SUPERPOSES, AUTRE, MANQUE, HORS = GENRES = "bon", "superposes", "autre", "manque", "hors"


def classer(suivie: np.ndarray | None, joueur: np.ndarray | None, autres: np.ndarray) -> str:
    """`joueur` vaut None quand il n'est pas à l'image. Le joueur suivi est celui que la boîte recouvre le mieux."""
    if suivie is None:
        return HORS if joueur is None else MANQUE
    recouvrement = 0.0 if joueur is None else float(iou(suivie, joueur[None])[0])
    plus_proche = float(iou(suivie, autres).max()) if len(autres) else 0.0
    if recouvrement > 0 and recouvrement >= plus_proche:
        return BON
    dedans = joueur is not None and float(part_commune(suivie, joueur[None])[0]) >= PART_DEDANS
    return SUPERPOSES if dedans else AUTRE


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("configuration", type=Path)
    analyseur.add_argument("--nom", required=True)
    analyseur.add_argument("--boites", type=Path, required=True)
    analyseur.add_argument("--sequence", required=True)
    analyseur.add_argument("--joueur", type=int, required=True)
    analyseur.add_argument("--debut", type=int, required=True, help="première image de l'extrait dans la séquence")
    analyseur.add_argument("--cadre", type=int, nargs=4, required=True, metavar=("LARGEUR", "HAUTEUR", "X", "Y"))
    a = analyseur.parse_args()

    boites = pd.read_parquet(a.boites, columns=["frame", "track_id", "x", "y", "w", "h"], filters=[("sequence", "==", a.sequence)])
    largeur, hauteur, x0, y0 = a.cadre
    boites["x2"], boites["y2"] = boites.x + boites.w, boites.y + boites.h
    aires = boites.w * boites.h
    for cote, bas, haut in (("x", x0, x0 + largeur), ("y", y0, y0 + hauteur), ("x2", x0, x0 + largeur), ("y2", y0, y0 + hauteur)):
        boites[cote] = boites[cote].clip(bas, haut)
    boites = boites[(boites.x2 - boites.x) * (boites.y2 - boites.y) >= PART_VISIBLE * aires]
    echelle = 1280 / largeur  # les extraits font 1280 pixels de large
    boites[["x", "x2"]] = (boites[["x", "x2"]] - x0) * echelle
    boites[["y", "y2"]] = (boites[["y", "y2"]] - y0) * echelle

    avis = []
    with open(config.charger(a.configuration).sortie / "journal.csv", encoding="utf-8") as fichier:
        for ligne in csv.DictReader(fichier):
            presentes = boites[boites.frame == int(ligne["image"]) + a.debut]
            cibles = presentes.track_id == a.joueur
            coins = presentes[["x", "y", "x2", "y2"]].to_numpy()
            suivie = np.array([float(ligne[c]) for c in ("x1", "y1", "x2", "y2")]) if ligne["x1"] else None
            avis.append(classer(suivie, coins[cibles][0] if cibles.any() else None, coins[~cibles]))
    avis = np.array(avis)

    chemin = RACINE / "vitrine/matchs" / a.nom / "donnees.json"
    donnees = json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else None
    ips = donnees["ips"] if donnees else 25.0
    print(a.nom, {genre: int((avis == genre).sum()) for genre in GENRES}, "sur", len(avis), "images")
    erreurs = [[debut, fin, genre] for genre in (AUTRE, MANQUE) for debut, fin in _reunir(avis == genre, round(ERREUR_MIN_S * ips))
               if fin - debut >= ERREUR_MIN_S * ips]
    for debut, fin, genre in sorted(erreurs):
        print(f"  {genre} : images {debut} à {fin - 1}")
    if donnees:
        donnees["controle"] = {genre: int((avis == genre).sum()) for genre in GENRES}
        donnees["bandes"]["erreurs"] = [[debut, fin, 1] for debut, fin, _ in sorted(erreurs)]
        donnees["moments"] = sorted([m for m in donnees["moments"] if m["genre"] not in (AUTRE, MANQUE)]
                                    + [{"genre": genre, "debut": debut, "fin": fin} for debut, fin, genre in erreurs],
                                    key=lambda moment: (moment["debut"], moment["fin"]))
        chemin.write_text(json.dumps(donnees, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    main()
