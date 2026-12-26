"""Le contour corrige un clic qui tombe dans la boîte d'un voisin."""

import numpy as np

from suivi_joueur import cible, clic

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
