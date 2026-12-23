"""Télécharge les poids des quatre modèles, pour que l'image Docker fonctionne ensuite sans Internet."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from suivi_joueur import apparence, contour, detection, lecteur  # noqa: E402
from suivi_joueur.config import Contour, Detection  # noqa: E402


def main() -> None:
    from reid import ReIDModel

    detection._charger_modele(Detection())
    contour.Contoureur(Contour().modele)
    ReIDModel.from_pretrained(apparence.ENCODEUR)
    lecteur.Lecteur()
    print("Poids prêts : détection, contour, apparence et numéros")


if __name__ == "__main__":
    main()
