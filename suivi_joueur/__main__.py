"""Ligne de commande : python -m suivi_joueur {apercu,lancer,evaluer} configuration.yaml"""

from __future__ import annotations

import argparse
import time
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

from . import cible, config, detection, evaluation, journal, rendu, suivi, video


def _pistes(reglages: config.Config) -> np.ndarray:
    debut = time.perf_counter()
    detections = detection.detecter(reglages.video, reglages.detection, reglages.sortie / "detections.npz")
    print(f"Détection : {time.perf_counter() - debut:.1f} s")
    debut = time.perf_counter()
    pistes = suivi.suivre(reglages.video, detections, reglages.suivi)
    print(f"Suivi : {time.perf_counter() - debut:.1f} s, {len(np.unique(pistes[:, 6]))} pistes")
    return pistes


def _nb_images(reglages: config.Config) -> int:
    # Compter en lisant : la durée annoncée par le fichier est parfois fausse.
    return sum(1 for _ in video.lire(reglages.video))


def apercu(reglages: config.Config) -> None:
    """Dessine les joueurs suivis sur une image, pour choisir la cible."""
    pistes = _pistes(reglages)
    numero = reglages.cible.image
    image = next((im for i, im in enumerate(video.lire(reglages.video)) if i == numero), None)
    if image is None:
        raise ValueError(f"La vidéo n'a pas d'image {numero}")
    print("piste  point à recopier dans la configuration")
    for _, x1, y1, x2, y2, _, piste in pistes[pistes[:, 0] == numero]:
        cv2.rectangle(image, (int(x1), int(y1)), (int(x2), int(y2)), (0, 255, 255), 1)
        cv2.putText(image, str(int(piste)), (int(x1), int(y1) - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 2)
        print(f"{int(piste):5d}  [{(x1 + x2) / 2:.0f}, {(y1 + y2) / 2:.0f}]")
    chemin = reglages.sortie / "apercu.jpg"
    cv2.imwrite(str(chemin), image)
    print(f"Aperçu : {chemin}")


def lancer(reglages: config.Config) -> None:
    pistes = _pistes(reglages)
    piste = cible.designer(pistes, reglages.cible.image, reglages.cible.point)
    positions = cible.trajectoire(pistes, piste, _nb_images(reglages))
    journal.ecrire(reglages.sortie / "journal.csv", positions, video.infos(reglages.video).ips)
    debut = time.perf_counter()
    rendu.rendre(reglages.video, positions, reglages.sortie / "joueur_isole.mp4", reglages.rendu)
    print(f"Rendu : {time.perf_counter() - debut:.1f} s")
    etats = Counter(p.etat.value for p in positions)
    print(f"Piste {piste} : " + ", ".join(f"{etat} {n}/{len(positions)}" for etat, n in etats.items()))
    print(f"Résultats dans {reglages.sortie}")


def evaluer(reglages: config.Config, annotations: Path) -> None:
    pistes = _pistes(reglages)
    resultats = evaluation.evaluer_tous(pistes, evaluation.lire_annotations(annotations), _nb_images(reglages))
    print("joueur  bien suivi  avant sortie du champ  transferts")
    for r in resultats:
        print(f"{r.joueur:6d}  {r.part_correcte:10.1%}  {r.part_avant_sortie:21.1%}  {r.transferts:10d}  {r.erreur}")
    if resultats:
        moyenne = np.mean([r.part_correcte for r in resultats])
        avant = np.mean([r.part_avant_sortie for r in resultats])
        print(f"Moyenne sur {len(resultats)} joueurs : {moyenne:.1%} bien suivi, "
              f"{avant:.1%} avant sortie du champ, "
              f"{sum(r.transferts for r in resultats)} transferts")


def main() -> None:
    analyseur = argparse.ArgumentParser(prog="suivi_joueur", description=__doc__)
    analyseur.add_argument("commande", choices=["apercu", "lancer", "evaluer"])
    analyseur.add_argument("configuration", type=Path)
    analyseur.add_argument("--annotations", type=Path, help="fichier gt.txt, pour « evaluer »")
    arguments = analyseur.parse_args()
    if arguments.commande == "evaluer" and arguments.annotations is None:
        analyseur.error("« evaluer » demande --annotations")
    try:
        reglages = config.charger(arguments.configuration)
        if arguments.commande == "apercu":
            apercu(reglages)
        elif arguments.commande == "lancer":
            lancer(reglages)
        else:
            evaluer(reglages, arguments.annotations)
    except (ValueError, FileNotFoundError) as erreur:
        raise SystemExit(f"Erreur : {erreur}") from erreur


if __name__ == "__main__":
    main()
