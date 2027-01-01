"""Mesure trois versions au basketball sur les matchs NBA neufs (règle : banc/basket_nba.md).

    python banc/basket_nba/mesurer.py n_0235 --donnees <dossier des vidéos> --sorties <dossier de travail>
    python banc/basket_nba/mesurer.py bilan

Un résultat déjà écrit n'est jamais refait.
"""

from __future__ import annotations

import argparse
import csv
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent.parent
sys.path[:0] = [str(RACINE), str(RACINE / "scripts"), str(ICI.parent / "basket_hand")]

import banc_mesure  # noqa: E402
import mesurer as precedent  # noqa: E402  (banc/basket_hand/mesurer.py)
from suivi_joueur import __main__ as programme  # noqa: E402
from suivi_joueur import config  # noqa: E402

precedent.ICI = ICI
COUPE = {"coupe_contact": 0.3, "continuite": 0.06}
VERSIONS = {"actuel": {}, "coupe": COUPE, "prudente": {**COUPE, "ecart_morceaux": 0.015}}


def mesurer(nom: str, donnees: Path, sorties: Path) -> None:
    precedent.partager_les_contours()
    for version, options in VERSIONS.items():
        chemin = ICI / "resultats" / version / f"{nom}.csv"
        if chemin.is_file():
            raise SystemExit(f"{version}, {nom} : déjà mesuré")
        r = config.charger(RACINE / "configs" / "basketball.yaml")
        r.joueur.numero = ""
        r.arbitre = replace(r.arbitre, **options)
        r.video, r.sortie = donnees / nom / "video.mp4", sorties / nom
        resultats, duree = programme.resultats(r, precedent.annotations(nom))
        chemin.parent.mkdir(parents=True, exist_ok=True)
        with open(chemin, "w", newline="", encoding="utf-8") as fichier:
            ecrivain = csv.writer(fichier)
            ecrivain.writerow(banc_mesure.COLONNES)
            ecrivain.writerows([nom, "basketball", "nouveau", m.joueur, m.images, m.correctes, m.ailleurs, m.transferts, duree, m.erreur]
                               for m in resultats)


def bilan() -> None:
    noms = sorted(c.stem for c in (ICI / "resultats" / "prudente").glob("*.csv"))
    scores = {v: [precedent.lire(v, nom) for nom in noms] for v in VERSIONS}
    print("| Match | Joueurs | " + " | ".join(f"{v} : juste / ailleurs" for v in VERSIONS) + " |\n" + "|---" * (len(VERSIONS) + 2) + "|")
    for rang, nom in enumerate(noms):
        print(f"| {nom} | {len(scores['actuel'][rang])} | " + " | ".join("{:.1f} / {:.1f}".format(*s[rang].mean(0)) for s in scores.values()) + " |")
    moyennes = {v: np.array([s.mean(0) for s in liste]) for v, liste in scores.items()}
    print(f"| **Moyenne** | {sum(map(len, scores['actuel']))} | " + " | ".join("{:.1f} / {:.1f}".format(*m.mean(0)) for m in moyennes.values()) + " |")
    tirages = np.random.default_rng(20270101).integers(0, len(noms), (precedent.TIRAGES, len(noms)))
    for version in ("coupe", "prudente"):
        for colonne, mesure in enumerate(("juste", "ailleurs")):
            ecarts = moyennes[version][:, colonne] - moyennes["actuel"][:, colonne]
            bas, haut = np.quantile(ecarts[tirages].mean(1), (0.025, 0.975))
            print(f"{version}, {mesure} : {ecarts.mean():+.1f} points (95 % : {bas:+.1f} à {haut:+.1f})")
        joueurs = np.concatenate([n[:, 0] - a[:, 0] for n, a in zip(scores[version], scores["actuel"])])
        print(f"{version} : {(joueurs > 10).sum()} joueurs gagnent plus de 10 points, {(joueurs < -10).sum()} en perdent plus de 10")


if __name__ == "__main__":
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("passage")
    analyseur.add_argument("--donnees", type=Path, default=RACINE / "donnees/basket_nba")
    analyseur.add_argument("--sorties", type=Path, default=RACINE / "sorties/basket_nba")
    a = analyseur.parse_args()
    bilan() if a.passage == "bilan" else mesurer(a.passage, a.donnees, a.sorties)
