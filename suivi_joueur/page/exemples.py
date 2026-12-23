"""Réponses enregistrées comme exemples corrigés, pour un futur réentraînement.

Chaque réponse donne un fichier JSON et des portraits : la dernière vue sûre du joueur,
les candidats, et celui que l'utilisateur a choisi. Rien ne quitte l'ordinateur.
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2

from .matchs import Match
from .questions import Question, Vue


def enregistrer(dossier: Path, match: Match, question: Question, choix: Vue | None) -> None:
    dossier.mkdir(parents=True, exist_ok=True)
    rang = len(match.etat["reponses"])
    retirer(dossier, match, rang)  # reste d'un essai précédent sur le même joueur
    nom = _nom(match, rang)
    portraits = {"reference": question.reference}
    portraits |= {f"candidat-{rang}": candidat.vue for rang, candidat in enumerate(question.candidats, 1)}
    if choix and choix not in portraits.values():
        portraits["choix"] = choix
    for role, vue in portraits.items():
        cv2.imwrite(str(dossier / f"{nom}-{role}.jpg"), match.vignette(vue))
    propose = next((c.vue for c in question.candidats if c.propose), None)
    exemple = {
        "match": match.etat["id"], "sport": match.etat["sport"], "extrait": match.etat["extrait"],
        "genre": question.genre,
        "images": {role: {"fichier": f"{nom}-{role}.jpg", "image": vue.image, "boite": vue.boite}
                   for role, vue in portraits.items()},
        "ressemblances": [round(c.ressemblance, 3) for c in question.candidats],
        "propose_par_le_programme": _role(portraits, propose),
        "bonne_reponse": _role(portraits, choix) or "aucun",
    }
    (dossier / f"{nom}.json").write_text(json.dumps(exemple, ensure_ascii=False, indent=1), encoding="utf-8")


def retirer(dossier: Path, match: Match, rang: int) -> None:
    """Efface l'exemple d'une réponse annulée."""
    for fichier in dossier.glob(f"{_nom(match, rang)}[-.]*"):
        fichier.unlink()


def _nom(match: Match, rang: int) -> str:
    """Le clic fait partie du nom : dans un même match, chaque joueur garde ses exemples."""
    x, y = match.etat["cible"]["point"]
    return f"{match.etat['id']}-i{match.etat['cible']['image']}x{x:.0f}y{y:.0f}-q{rang:02d}"


def _role(portraits: dict[str, Vue], vue: Vue | None) -> str | None:
    return next((role for role, v in portraits.items() if role != "reference" and v == vue), None)
