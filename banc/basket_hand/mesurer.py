"""Mesure la version actuelle et la version « coupe aux contacts » sur un passage (règle : banc/basket_hand.md).

    python banc/basket_hand/mesurer.py b_42Vr --donnees <dossier des vidéos> --sorties <dossier de travail>
    python banc/basket_hand/mesurer.py bilan

Le nom d'un passage commence par b_ (basketball) ou h_ (handball). Un résultat déjà écrit n'est jamais refait.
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
sys.path[:0] = [str(RACINE), str(RACINE / "scripts")]

import banc_mesure  # noqa: E402
from suivi_joueur import __main__ as programme  # noqa: E402
from suivi_joueur import config, contacts, evaluation  # noqa: E402

VERSIONS = {"actuel": {}, "coupe": {"coupe_contact": 0.3, "continuite": 0.06}}
CONNUES_MINIMUM = 50  # images ; en dessous, le score d'un joueur ne voudrait rien dire
TIRAGES = 10_000


def annotations(nom: str) -> np.ndarray:
    lignes = evaluation.lire_annotations(ICI / "annotations" / f"{nom}.txt")
    connues = lignes[lignes[:, 3] > lignes[:, 1], 5]
    return lignes[[(connues == joueur).sum() >= CONNUES_MINIMUM for joueur in lignes[:, 5]]]


def partager_les_contours() -> None:
    """La vérification par le contour est la même dans les deux versions : ne la calculer qu'une fois."""
    calculer, connus = contacts.corriger, {}

    def corriger(video, pistes, reglages, cache, cibles):
        cle = pistes.tobytes(), repr(reglages), tuple(sorted(cibles))
        if cle not in connus:
            connus[cle] = calculer(video, pistes, reglages, cache, cibles)
        return connus[cle].copy()

    contacts.corriger = corriger


def mesurer(nom: str, donnees: Path, sorties: Path) -> None:
    sport = {"b": "basketball", "h": "handball"}[nom[0]]
    partager_les_contours()
    for version, options in VERSIONS.items():
        chemin = ICI / "resultats" / version / f"{nom}.csv"
        if chemin.is_file():
            raise SystemExit(f"{version}, {nom} : déjà mesuré")
        r = config.charger(RACINE / "configs" / f"{sport}.yaml")
        r.joueur.numero = ""
        r.arbitre = replace(r.arbitre, **options)
        r.video, r.sortie = donnees / nom / "video.mp4", sorties / nom
        resultats, duree = programme.resultats(r, annotations(nom))
        chemin.parent.mkdir(parents=True, exist_ok=True)
        with open(chemin, "w", newline="", encoding="utf-8") as fichier:
            ecrivain = csv.writer(fichier)
            ecrivain.writerow(banc_mesure.COLONNES)
            ecrivain.writerows([nom, sport, "nouveau", m.joueur, m.images, m.correctes, m.ailleurs, m.transferts, duree, m.erreur]
                               for m in resultats)


def lire(version: str, nom: str) -> np.ndarray:
    """Une ligne par joueur : part d'images justes, part d'images ailleurs (en %)."""
    with open(ICI / "resultats" / version / f"{nom}.csv", encoding="utf-8") as fichier:
        return np.array([[100 * int(l["correctes"]) / int(l["images"]), 100 * int(l["ailleurs"]) / int(l["duree"])]
                         for l in csv.DictReader(fichier)])


def bilan() -> None:
    hasard = np.random.default_rng(20261229)
    for lettre, sport in (("b", "Basketball"), ("h", "Handball")):
        noms = sorted(c.stem for c in (ICI / "resultats" / "coupe").glob(f"{lettre}_*.csv"))
        if not noms:
            continue
        scores = {v: [lire(v, nom) for nom in noms] for v in VERSIONS}
        print(f"\n| {sport} | Joueurs | Actuel : juste / ailleurs | Coupe : juste / ailleurs |\n|---|---|---|---|")
        for nom, a, c in zip(noms, scores["actuel"], scores["coupe"]):
            print(f"| {nom} | {len(a)} | " + " | ".join("{:.1f} / {:.1f}".format(*s.mean(0)) for s in (a, c)) + " |")
        moyennes = {v: np.array([s.mean(0) for s in scores[v]]) for v in VERSIONS}
        print(f"| **Moyenne** | {sum(map(len, scores['actuel']))} | "
              + " | ".join("{:.1f} / {:.1f}".format(*m.mean(0)) for m in moyennes.values()) + " |")
        ecarts = moyennes["coupe"][:, 0] - moyennes["actuel"][:, 0]
        tires = ecarts[hasard.integers(0, len(noms), (TIRAGES, len(noms)))].mean(1)
        joueurs = np.concatenate([c[:, 0] - a[:, 0] for a, c in zip(scores["actuel"], scores["coupe"])])
        print(f"Gain {ecarts.mean():+.1f} points (95 % : {np.quantile(tires, .025):+.1f} à {np.quantile(tires, .975):+.1f}) ; "
              f"{(joueurs > 10).sum()} joueurs gagnent plus de 10 points, {(joueurs < -10).sum()} en perdent plus de 10")


if __name__ == "__main__":
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("passage")
    analyseur.add_argument("--donnees", type=Path, default=RACINE / "donnees/basket_hand")
    analyseur.add_argument("--sorties", type=Path, default=RACINE / "sorties/basket_hand")
    a = analyseur.parse_args()
    bilan() if a.passage == "bilan" else mesurer(a.passage, a.donnees, a.sorties)
