"""Mesure ce que les questions de la page apportent au suivi, sur un extrait annoté.

Un clic est simulé sur chaque joueur de la première image. Les annotations répondent
ensuite aux questions, comme le ferait une personne qui ne se trompe jamais : le
résultat est donc un maximum. Avec `--refus`, elle répond toujours « aucun ».

Exemple : python scripts/evaluer_questions.py configs/football.yaml --annotations donnees/v_G-vNjfx1GGc_c008/gt.txt
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from suivi_joueur import cible, config, evaluation, video  # noqa: E402
from suivi_joueur.__main__ import _identites, _nb_images, _pistes, _trou_max, _verifier_contacts  # noqa: E402
from suivi_joueur.geometrie import iou  # noqa: E402
from suivi_joueur.page.questions import Question, Reponse, Suivi, Vue, appliquer, poser  # noqa: E402
from suivi_joueur.page.travail import empreintes_rangees  # noqa: E402

QUESTIONS_MAXIMUM = 15


def joueur_vu(attendus: np.ndarray, vue: Vue) -> int | None:
    presents = attendus[attendus[:, 0] == vue.image]
    scores = iou(np.array(vue.boite), presents[:, 1:5]) if len(presents) else np.zeros(1)
    return int(presents[scores.argmax(), 5]) if scores.max() >= 0.5 else None


def bonne_reponse(attendus: np.ndarray, question: Question, joueur: int) -> Vue | None:
    return next((c.vue for c in question.candidats if joueur_vu(attendus, c.vue) == joueur), None)


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("configuration", type=Path)
    analyseur.add_argument("--annotations", type=Path, required=True)
    analyseur.add_argument("--refus", action="store_true")
    arguments = analyseur.parse_args()
    reglages = config.charger(arguments.configuration)
    attendus = evaluation.lire_annotations(arguments.annotations)

    pistes = _pistes(reglages)
    pistes, identites = _verifier_contacts(
        reglages, pistes, _identites(reglages, pistes), evaluation.pistes_designees(pistes, evaluation.clics(attendus)))
    vues, vecteurs = empreintes_rangees(reglages, pistes)
    nb_images, trou_max, infos = _nb_images(reglages), _trou_max(reglages), video.infos(reglages.video)

    avant, apres, genres, utiles = [], [], Counter(), Counter()
    print("joueur   avant   après  questions  transferts avant/après")
    for ligne in attendus[attendus[:, 0] == 0]:
        joueur = int(ligne[5])
        try:
            piste = cible.designer(pistes, 0, evaluation._centre(ligne))
        except ValueError:
            continue
        suivi = Suivi(pistes, identites, piste, vues, vecteurs, infos.ips, nb_images)
        reponses: list[Reponse] = []

        def mesurer() -> evaluation.Resultat:
            corrigees, du_joueur = appliquer(suivi, reponses)
            positions = cible.trajectoire(corrigees, du_joueur, nb_images, trou_max, infos.cadre)
            return evaluation.mesurer(positions, attendus, joueur)

        avant.append(mesurer())
        while (ouvertes := poser(suivi, reponses)) and len(reponses) < QUESTIONS_MAXIMUM:
            question = ouvertes[0]
            choix = None if arguments.refus else bonne_reponse(attendus, question, joueur)
            propose = next((c.vue for c in question.candidats if c.propose), None)
            reponses.append(Reponse(question, choix))
            genres[question.genre] += 1
            utiles[question.genre] += choix != propose
        apres.append(mesurer())
        print(f"{joueur:6d}  {avant[-1].part_correcte:6.1%}  {apres[-1].part_correcte:6.1%}  {len(reponses):9d}  "
              f"{avant[-1].transferts:10d} / {apres[-1].transferts}")
    print(f"Moyenne : {np.mean([r.part_correcte for r in avant]):.1%} avant, {np.mean([r.part_correcte for r in apres]):.1%} après, "
          f"{sum(genres.values()) / len(avant):.1f} questions par joueur, "
          f"transferts {sum(r.transferts for r in avant)} puis {sum(r.transferts for r in apres)}")
    print("Questions qui changent le suivi : " + ", ".join(f"{g} {utiles[g]}/{n}" for g, n in genres.items()))


if __name__ == "__main__":
    main()
