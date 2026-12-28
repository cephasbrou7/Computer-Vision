"""Calculs longs, lancés par la page dans un processus à part : python -m suivi_joueur.page.travail {suivre,rendre} dossier"""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterable, Iterator
from pathlib import Path

import numpy as np

from .. import apparence, cible, config, contour, journal, plans, relais, rendu, silhouette, stats, video
from ..__main__ import _identites, _nb_images, _pistes, _preciser, _prolonger, _trou_max, _utiliser_numeros, _verifier_contacts
from ..etiquette import boites_voisines
from .matchs import Match
from .questions import Suivi, appliquer


def suivre(reglages: config.Config) -> Suivi:
    """Même suite d'étapes que « lancer », jusqu'à l'identité du joueur."""
    pistes = _pistes(reglages, reglages.cible.points)
    points = _preciser(reglages, pistes, reglages.cible.points)
    piste = cible.designer(pistes, *points[0])
    print("Étape : identité", flush=True)
    identites = _identites(reglages, pistes)
    print("Étape : contacts", flush=True)
    pistes, identites = _verifier_contacts(reglages, pistes, identites, [piste])
    print("Étape : numéros", flush=True)
    pistes, identites = _utiliser_numeros(reglages, pistes, identites, points)
    piste = cible.designer(pistes, *points[0])
    identites, designees = _prolonger(reglages, pistes, identites, [piste])
    pistes, identites = relais.reunir(pistes, identites, designees)
    vues, vecteurs = empreintes_rangees(reglages, pistes)
    return Suivi(pistes, identites, piste, vues, vecteurs, video.infos(reglages.video).ips, _nb_images(reglages))


def empreintes_rangees(reglages: config.Config, pistes: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Vues choisies pour chaque piste et leurs empreintes, ligne par ligne. Elles sont déjà sur disque."""
    vues = apparence.choisir_vues(pistes)
    empreintes = apparence.empreintes(reglages.video, pistes, reglages.sortie / "empreintes.npz", reglages.arbitre.apparence)
    vecteurs = np.zeros((len(vues), next(iter(empreintes.values())).shape[1]))
    for numero, valeurs in empreintes.items():
        vecteurs[vues[:, 6] == numero] = valeurs
    return vues, vecteurs


def rendre(reglages: config.Config, suivi: Suivi, reponses: list) -> None:
    pistes, du_joueur = appliquer(suivi, reponses)
    positions = cible.trajectoire(pistes, du_joueur, suivi.nb_images, _trou_max(reglages), video.infos(reglages.video).cadre,
                                   coupures := plans.coupures(reglages.video))
    if reglages.rendu.silhouette:
        images = silhouette.silhouettes(reglages.video, positions, contour.Contoureur(reglages.contour.modele))
    else:
        images = ((image, None) for image in video.lire(reglages.video))
    voisines = boites_voisines(pistes, positions)
    # Écrire à côté puis remplacer : la page ne montre jamais une vidéo à moitié écrite.
    provisoire = reglages.sortie / "joueur_isole.tmp.mp4"
    rendu.rendre(_compter(images), positions, video.infos(reglages.video), provisoire, reglages.rendu,
                 voisines, reglages.joueur, reglages.affichage, coupures)
    provisoire.replace(reglages.sortie / "joueur_isole.mp4")
    journal.ecrire(reglages.sortie / "journal.csv", positions, suivi.ips)
    mesures = stats.calculer(positions, voisines, suivi.ips)
    reperes = {"bandes": stats.bandes(mesures), "moments": stats.moments(mesures)}
    (reglages.sortie / "reperes.json").write_text(json.dumps(reperes), encoding="utf-8")


def _compter(images: Iterable) -> Iterator:
    for numero, image in enumerate(images, 1):
        yield image
        if numero % 5 == 0:
            print(f"Rendu : {numero} images", flush=True)


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("commande", choices=["suivre", "rendre"])
    analyseur.add_argument("dossier", type=Path)
    arguments = analyseur.parse_args()
    reglages = config.charger(arguments.dossier / "config.yaml")
    chemin = arguments.dossier / "suivi.npz"
    try:
        if arguments.commande == "suivre":
            suivre(reglages).enregistrer(chemin)
        else:
            rendre(reglages, Suivi.lire(chemin), Match(arguments.dossier).reponses)
    except ValueError as erreur:
        raise SystemExit(f"Erreur : {erreur}") from erreur


if __name__ == "__main__":
    main()
