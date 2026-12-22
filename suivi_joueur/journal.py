"""Module 6 : journal de suivi, une ligne par image."""

from __future__ import annotations

import csv
from pathlib import Path

from .cible import Position

COLONNES = ["image", "temps_s", "etat", "piste", "x1", "y1", "x2", "y2", "confiance"]


def ecrire(chemin: Path, positions: list[Position], ips: float) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with chemin.open("w", newline="", encoding="utf-8") as fichier:
        journal = csv.writer(fichier)
        journal.writerow(COLONNES)
        for p in positions:
            boite = [f"{v:.1f}" for v in p.boite] if p.boite else [""] * 4
            journal.writerow([
                p.image, f"{p.image / ips:.3f}", p.etat.value,
                "" if p.piste is None else p.piste, *boite,
                "" if p.confiance is None else f"{p.confiance:.3f}",
            ])
