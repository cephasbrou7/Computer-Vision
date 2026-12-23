"""Ouvre la page web : python -m suivi_joueur.page"""

from __future__ import annotations

import argparse
import shutil
import threading
import webbrowser
from pathlib import Path

from .matchs import Match
from .serveur import Atelier, creer

RACINE = Path(__file__).resolve().parents[2]


def main() -> None:
    analyseur = argparse.ArgumentParser(prog="suivi_joueur.page", description=__doc__)
    analyseur.add_argument("--port", type=int, default=8000)
    analyseur.add_argument("--adresse", default="127.0.0.1", help="0.0.0.0 dans Docker")
    analyseur.add_argument("--dossier", type=Path, default=Path("sorties/page"), help="matchs ouverts et résultats")
    analyseur.add_argument("--configurations", type=Path, default=RACINE / "configs", help="un fichier par sport")
    analyseur.add_argument("--video", type=Path, help="ouvre directement cette vidéo, par exemple dans Colab")
    analyseur.add_argument("--colab", action="store_true", help="accepte l'adresse donnée par Colab")
    analyseur.add_argument("--sans-navigateur", action="store_true")
    arguments = analyseur.parse_args()

    dossier = arguments.dossier.resolve()
    lien = f"http://localhost:{arguments.port}"
    if arguments.video:
        if not arguments.video.is_file():
            analyseur.error(f"vidéo introuvable : {arguments.video}")
        match = Match.creer(dossier, arguments.video.name)
        shutil.copyfile(arguments.video, match.source)
        match.analyser_source()
        lien += f"/#{match.etat['id']}"
    serveur = creer(Atelier(dossier, arguments.configurations), arguments.adresse, arguments.port, arguments.colab)
    print(f"Page ouverte : {lien}   (Ctrl+C pour arrêter)", flush=True)
    if not (arguments.sans_navigateur or arguments.colab) and arguments.adresse == "127.0.0.1":
        threading.Timer(0.5, webbrowser.open, [lien]).start()
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        print("\nPage fermée.")


if __name__ == "__main__":
    main()
