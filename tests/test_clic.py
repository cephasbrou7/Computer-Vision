"""Le contour corrige un clic qui tombe dans la boîte d'un voisin."""

import numpy as np

from suivi_joueur import cible, clic, moment

CLIC = (0, (130.0, 150.0))


def _pistes() -> np.ndarray:
    """La piste 1 couvre le clic dès le début ; le joueur caché, à sa droite, n'a une piste qu'à l'image 5."""
    voisin = [(n, 100, 100, 140, 200, 0.9, 1) for n in range(20)]
    cache = [(n, 125, 100, 165, 200, 0.9, 2) for n in range(5, 20)]
    return np.array(voisin + cache, float)


def _contours(gauche: int, droite: int) -> list[tuple[np.ndarray, np.ndarray]]:
    masque = np.zeros((200, 200), bool)
    masque[60:140, gauche - 50:droite - 50] = True
    return [(masque, np.array([50, 50]))] * 20


def test_le_contour_designe_le_joueur_cache():
    pistes = _pistes()
    assert cible.designer(pistes, *CLIC) == 1
    nouveau = clic.choisir(pistes, CLIC, _contours(128, 164))
    assert nouveau[0] == 5
    assert cible.designer(pistes, *nouveau) == 2


def test_un_clic_juste_ne_change_pas():
    assert clic.choisir(_pistes(), CLIC, _contours(102, 138)) == CLIC


def test_un_contour_hors_de_toute_piste_ne_change_rien():
    assert clic.choisir(_pistes(), CLIC, _contours(200, 230)) == CLIC
    assert clic.choisir(_pistes(), CLIC, []) == CLIC


def test_joueur_degage():
    boites = [(100, 100, 150, 200), (140, 100, 190, 200), (400, 100, 450, 200), (5, 100, 55, 200)]  # collés, collés, seul, au bord
    assert moment.degages(boites, (1280, 720)).tolist() == [False, False, True, False]
    assert moment.degages([], (1280, 720)).tolist() == []


def test_meilleure_vue_au_milieu_du_plus_long_passage_seul():
    seul_a_la_fin = [(i, 100, 100, 150, 200, 0.9, 1) for i in range(30)]
    voisin = [(i, 110, 100, 160, 200, 0.9, 2) for i in range(5, 10)]  # collé à la piste 1 : elle est seule de 0 à 4 puis de 10 à 29
    revenu = [(i, 600, 100, 650, 200, 0.9, 3) for i in range(40, 45)]  # même joueur que la piste 1, plus brièvement
    pistes = np.array(seul_a_la_fin + voisin + revenu, dtype=float)
    vues = moment.meilleures_vues(pistes, {1: 1, 2: 2, 3: 1}, (1280, 720))
    assert [(v.image, v.degage, v.suivi) for v in vues] == [(20, 20, 35)]  # le voisin n'est jamais seul
    dessin = moment.planche([np.zeros((720, 1280, 3), np.uint8)] * 45, vues, 30.0)
    assert dessin.shape == (260, 1200, 3) and not dessin[100, 100].any()
