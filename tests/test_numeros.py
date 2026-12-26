"""Tests des numéros de maillot sur des données fabriquées, sans modèle."""

from pathlib import Path

import numpy as np
import pytest

from suivi_joueur import arbitre, config, maillots, numeros
from suivi_joueur.__main__ import _utiliser_numeros
from suivi_joueur.lecteur import Lecteur
from suivi_joueur.numeros import Lecture


def piste(numero, images, x=100.0):
    return [(i, x, 50, x + 40, 150, 0.9, numero) for i in images]


def lectures(piste, images, numero, confiance=0.95):
    return [Lecture(i, piste, numero, confiance) for i in images]


def empreintes(angles):
    return {n: np.array([[np.cos(a), np.sin(a)]]) for n, a in angles.items()}


def test_vote_majoritaire():
    lues = lectures(1, range(5), "7") + lectures(1, [9], "1")
    assert numeros.voter(lues, 3.0) == "7"
    assert numeros.voter(lues, 9.0) is None  # pas assez de lectures
    assert numeros.voter(lectures(1, range(3), "7") + lectures(1, range(3), "4"), 1.0) is None  # partagé
    assert numeros.voter(lectures(1, range(9), "7", confiance=0.3), 1.0) is None  # peu sûr


def test_un_chiffre_seul_complete_le_nombre():
    assert numeros.voter(lectures(1, range(4), "1") + lectures(1, range(3), "11"), 1.0) == "11"
    assert numeros.voter(lectures(1, range(9), "1") + lectures(1, [9], "11"), 1.0) == "1"


@pytest.mark.parametrize("a, b, attendu", [("1", "11", True), ("7", "7", True), ("7", "11", False), ("12", "21", False)])
def test_numeros_compatibles(a, b, attendu):
    assert numeros.compatibles(a, b) is attendu


def test_joueurs_masques_ou_petits_non_lus():
    petit = [(0, 500, 50, 510, 80, 0.9, 3)]
    pistes = np.array(piste(1, range(4)) + piste(2, [3], x=110.0) + petit, dtype=float)
    assert numeros.choisir_vues(pistes)[:, [0, 6]].tolist() == [[0, 1]]


def test_coupe_au_contact_quand_le_numero_change():
    pistes = np.array(piste(1, range(60)) + piste(2, [30], x=110.0), dtype=float)
    lues = lectures(1, range(0, 27, 3), "7") + lectures(1, range(36, 60, 3), "4")
    coupees, lues, coupes = numeros.separer(pistes, lues, {})
    assert coupes == 1
    assert coupees[coupees[:, 6] == 1, 0].max() == 29
    assert {lecture.piste for lecture in lues if lecture.numero == "4"} == {3}


def test_pas_de_coupe_pour_quelques_erreurs():
    pistes = np.array(piste(1, range(60)), dtype=float)
    lues = lectures(1, range(0, 60, 3), "7") + lectures(1, [31, 34], "4")
    assert numeros.separer(pistes, lues, {})[2] == 0


def test_meme_numero_a_deux_endroits():
    pistes = np.array(piste(1, range(60)) + piste(2, range(30, 60), x=400.0) + piste(3, [25], x=110.0), dtype=float)
    lues = lectures(1, range(0, 20, 3), "7") + lectures(2, range(33, 60, 3), "7")
    coupees, _, coupes = numeros.separer(pistes, lues, empreintes({1: 0.0, 2: 0.1}))
    assert coupes == 1
    assert coupees[coupees[:, 6] == 1, 0].max() == 24
    # Deux adversaires peuvent porter le même numéro.
    assert numeros.separer(pistes, lues, empreintes({1: 0.0, 2: 1.5}))[2] == 0


def test_meme_numero_dans_l_autre_equipe():
    """Le 13 d'une équipe ressemble assez à celui de l'autre pour l'apparence, mais pas pour la couleur du maillot."""
    rouge, blanc = np.array([1.0, 0.0]), np.array([0.0, 1.0])
    pistes = np.array(piste(1, range(20)) + piste(2, range(30, 50)), dtype=float)
    apparences = empreintes({1: 0.0, 2: 0.75})
    lues = lectures(1, range(5), "13") + lectures(2, range(30, 35), "13")
    assert arbitre.regrouper(pistes, apparences, config.Arbitre(), lues, {1: rouge, 2: rouge}) == {1: 1, 2: 1}
    assert arbitre.regrouper(pistes, apparences, config.Arbitre(), lues, {1: rouge, 2: blanc}) == {1: 1, 2: 2}
    assert arbitre.regrouper(pistes, apparences, config.Arbitre(), lues, {1: rouge}) == {1: 1, 2: 1}  # maillot jamais vu

    pistes = np.array(piste(1, range(60)) + piste(2, range(30, 60), x=400.0) + piste(3, [25], x=110.0), dtype=float)
    lues = lectures(1, range(0, 20, 3), "13") + lectures(2, range(33, 60, 3), "13")
    assert numeros.separer(pistes, lues, empreintes({1: 0.0, 2: 0.1}), {1: rouge, 2: rouge})[2] == 1
    assert numeros.separer(pistes, lues, empreintes({1: 0.0, 2: 0.1}), {1: rouge, 2: blanc})[2] == 0


def test_couleurs_du_maillot_par_piste(monkeypatch):
    image = np.zeros((200, 600, 3), np.uint8)
    image[:, 80:160], image[:, 380:460] = (0, 0, 255), (255, 0, 0)
    monkeypatch.setattr(maillots.video, "lire", lambda _: iter([image] * 3))
    pistes = np.array(piste(1, [0]) + piste(2, range(3), x=400.0) + piste(3, [2]), dtype=float)
    couleurs = maillots.par_piste(Path("match.mp4"), pistes, pistes)
    assert maillots.meme_equipe(couleurs[1], couleurs[3])
    assert not maillots.meme_equipe(couleurs[1], couleurs[2])


def test_arbitre_suit_les_numeros():
    pistes = np.array(piste(1, range(20)) + piste(2, range(30, 50)) + piste(3, range(60, 80)), dtype=float)
    apparences = empreintes({1: 0.0, 2: 0.1, 3: 0.75})  # la piste 2 ressemble à la 1, pas la 3
    lues = lectures(1, range(5), "7") + lectures(2, range(30, 35), "4") + lectures(3, range(60, 65), "7")
    assert arbitre.regrouper(pistes, apparences, config.Arbitre())[2] == 1
    assert arbitre.regrouper(pistes, apparences, config.Arbitre(), lues) == {1: 1, 2: 2, 3: 1}


def test_numero_donne_par_l_utilisateur():
    lues = numeros.ajouter_choix(lectures(1, [0], "1"), 1, 0, "7")
    assert numeros.voter(lues, config.Numeros().votes_coupe) == "7"


def test_lecture_coupee_dans_la_configuration():
    pistes = np.array(piste(1, range(5)), dtype=float)
    reglages = config.Config(video=Path("match.mp4"), sortie=Path("sorties"), numeros=config.Numeros(actif=False))
    obtenues, identites = _utiliser_numeros(reglages, pistes, {1: 1})
    assert obtenues is pistes and identites == {1: 1}


def test_lecteur_livre_avec_le_programme():
    """Les poids du dépôt se chargent, et une image sans maillot ne donne pas de numéro sûr."""
    [(numero, confiance)] = Lecteur().lire([np.full((60, 40, 3), 128, np.uint8)])
    assert numero.isdecimal() and confiance < numeros.CONFIANCE


def test_un_rival_au_numero_different_garde_le_doute():
    """La piste 3 revient sans numéro lu. La 4, visible en même temps, ressemble autant à la 1 : l'arbitre s'abstient."""
    pistes = np.array(piste(1, range(20)) + piste(3, range(30, 50)) + piste(4, range(30, 50), x=300.0), dtype=float)
    lues = lectures(1, range(5), "4") + lectures(4, range(30, 35), "6")
    identites = arbitre.regrouper(pistes, empreintes({1: 0.0, 3: 0.1, 4: -0.1}), config.Arbitre(), lues)
    assert identites == {1: 1, 3: 3, 4: 4}
