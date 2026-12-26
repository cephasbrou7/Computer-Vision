"""Mesure une version du programme sur un passage du test final (voir PROTOCOLE.md).

    python banc/test_final/mesurer.py figee foot_iF9b --donnees <dossier des vidéos> --sorties <dossier de travail>
    python banc/test_final/mesurer.py bilan

Un résultat déjà écrit n'est jamais refait : chaque version n'est mesurée qu'une fois.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import numpy as np
import yaml

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent.parent
sys.path[:0] = [str(RACINE), str(RACINE / "scripts")]

import banc_mesure  # noqa: E402
from suivi_joueur import __main__ as programme  # noqa: E402
from suivi_joueur import config, evaluation  # noqa: E402

VERSIONS = {"figee": "Figée", "communs": "Réglages communs", "suivi_seul": "Suivi seul"}
CONNUES_MINIMUM = 50  # images ; en dessous, le score d'un joueur ne voudrait rien dire
MEMES_REGLAGES = {"basketball", "rugby"}  # sports où « figée » et « réglages communs » sont identiques
TIRAGES = 10_000


def reglages(version: str, sport: str) -> config.Config:
    r = config.charger(RACINE / "configs" / f"{sport if version == 'figee' else 'basketball'}.yaml")
    r.joueur.numero = ""
    if version == "suivi_seul":
        r.contour.actif = r.arbitre.actif = r.numeros.actif = False
    return r


def annotations(nom: str) -> np.ndarray:
    lignes = evaluation.lire_annotations(ICI / "annotations" / f"{nom}.txt")
    connues = lignes[lignes[:, 3] > lignes[:, 1], 5]
    return lignes[[(connues == joueur).sum() >= CONNUES_MINIMUM for joueur in lignes[:, 5]]]


def mesurer(version: str, passage: dict, donnees: Path, sorties: Path) -> None:
    nom, sport = passage["nom"], passage["sport"]
    chemin = ICI / "resultats" / version / f"{nom}.csv"
    if chemin.is_file():
        raise SystemExit(f"{version}, {nom} : déjà mesuré")
    r = reglages(version, sport)
    r.video, r.sortie = donnees / nom / "video.mp4", sorties / version / nom
    resultats, duree = programme.resultats(r, annotations(nom))
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with open(chemin, "w", newline="", encoding="utf-8") as fichier:
        ecrivain = csv.writer(fichier)
        ecrivain.writerow(banc_mesure.COLONNES)
        ecrivain.writerows([nom, sport, "nouveau", m.joueur, m.images, m.correctes, m.ailleurs, m.transferts, duree, m.erreur]
                           for m in resultats)


def lire(version: str) -> list[dict]:
    lignes = []
    for passage in passages():
        source = "figee" if version == "communs" and passage["sport"] in MEMES_REGLAGES else version
        chemin = ICI / "resultats" / source / f"{passage['nom']}.csv"
        if chemin.is_file():
            with open(chemin, encoding="utf-8") as fichier:
                lignes += csv.DictReader(fichier)
    return lignes


def ensemble(lignes: list[dict]) -> np.ndarray:
    return np.mean(list(banc_mesure.moyennes(lignes)[1].values()), axis=0)


def retirages(version: str) -> np.ndarray:
    """Moyennes obtenues en retirant au sort, avec remise, les joueurs de chaque passage."""
    hasard = np.random.default_rng(20261225)
    par_sport: dict[str, list] = {}
    par_passage: dict[tuple, list] = {}
    for ligne in lire(version):
        par_passage.setdefault((ligne["sport"], ligne["passage"]), []).append(int(ligne["correctes"]) / int(ligne["images"]))
    for (sport, _), justes in par_passage.items():
        tires = hasard.integers(0, len(justes), (TIRAGES, len(justes)))
        par_sport.setdefault(sport, []).append(np.array(justes)[tires].mean(axis=1))
    return np.mean([np.mean(p, axis=0) for p in par_sport.values()], axis=0)


def bilan() -> None:
    tables = {v: banc_mesure.moyennes(lire(v)) for v in VERSIONS}
    print("| Passage | " + " | ".join(VERSIONS.values()) + " |\n|" + " --- |" * (len(VERSIONS) + 1))
    for rang in (0, 1):
        for cle in tables["figee"][rang]:
            print(f"| {cle} | " + " | ".join("{:.1%} ({:.1%})".format(*tables[v][rang][cle]) for v in VERSIONS) + " |")
    print("| Moyenne des sports | " + " | ".join("{:.1%} ({:.1%})".format(*ensemble(lire(v))) for v in VERSIONS) + " |")
    tires = {v: retirages(v) for v in VERSIONS}  # même graine : les mêmes joueurs sont tirés pour les trois versions
    for v in VERSIONS:
        print(f"{VERSIONS[v]} : intervalle à 95 % de {np.quantile(tires[v], .025):.1%} à {np.quantile(tires[v], .975):.1%}")
    for v in list(VERSIONS)[1:]:
        ecart = tires["figee"] - tires[v]
        print(f"Figée moins {VERSIONS[v]} : de {100 * np.quantile(ecart, .025):+.1f} à {100 * np.quantile(ecart, .975):+.1f} points")


def passages() -> list[dict]:
    return yaml.safe_load((ICI / "passages.yaml").read_text(encoding="utf-8"))


if __name__ == "__main__":
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("version", choices=[*VERSIONS, "bilan"])
    analyseur.add_argument("passage", nargs="?")
    analyseur.add_argument("--donnees", type=Path, default=RACINE / "donnees/test_final")
    analyseur.add_argument("--sorties", type=Path, default=RACINE / "sorties/test_final")
    a = analyseur.parse_args()
    if a.version == "bilan":
        bilan()
    else:
        mesurer(a.version, next(p for p in passages() if p["nom"] == a.passage), a.donnees, a.sorties)
