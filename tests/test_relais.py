"""Reprise du joueur par son contour, sans charger SAM : les contours sont donnés à la main."""

from types import SimpleNamespace

import numpy as np
import pytest

from suivi_joueur import relais

IPS = 25


def piste(numero, debut, fin, x):
    return [[image, x, 100, x + 40, 200, 0.9, numero] for image in range(debut, fin + 1)]


@pytest.fixture(autouse=True)
def video_fictive(monkeypatch):
    monkeypatch.setattr(relais.video, "infos", lambda _: SimpleNamespace(ips=IPS, cadre=(1000, 500)))
    monkeypatch.setattr(relais.plans, "coupures", lambda _: ())


def prolonger(pistes, designees, suivre, identites=None):
    pistes = np.array(pistes, float)
    identites = identites or {int(p): int(p) for p in np.unique(pistes[:, 6])}
    return relais.prolonger(None, pistes, identites, designees, 200, 50, suivre)


def reste_en(x):
    """Contour qui reste au même endroit."""
    return lambda debut, fin, boite: [np.array([x, 100, x + 40, 200.0])] * (fin - debut + 1)


def test_reprend_la_piste_nee_sous_le_contour():
    _, designees = prolonger(piste(1, 0, 10, 300) + piste(2, 20, 150, 300) + piste(3, 20, 150, 600), [1], reste_en(300))
    assert designees == [1, 2]


def test_ne_prend_pas_un_joueur_deja_la():
    _, designees = prolonger(piste(1, 0, 10, 300) + piste(2, 0, 150, 400), [1], reste_en(400))
    assert designees == [1]


def test_ne_cherche_pas_un_joueur_sorti_de_l_image():
    def jamais(*_):
        raise AssertionError("le contour ne doit pas être lancé")
    _, designees = prolonger(piste(1, 0, 10, 2) + piste(2, 20, 150, 2), [1], jamais)
    assert designees == [1]


def test_ne_cherche_plus_un_joueur_deja_bien_vu():
    fin = int(relais.PEU_VU_S * IPS) + 10
    _, designees = prolonger(piste(1, 0, fin, 300) + piste(2, fin + 10, 190, 300), [1], reste_en(300))
    assert designees == [1]


def test_une_identite_incompatible_n_est_pas_reprise_en_entier():
    pistes = piste(1, 0, 10, 300) + piste(4, 0, 15, 700) + piste(2, 20, 150, 300)
    identites, designees = prolonger(pistes, [1], reste_en(300), {1: 1, 4: 4, 2: 4})
    assert designees == [1, 2]
    assert identites[2] != identites[4]


def test_le_rappel_de_l_utilisateur_garde_le_dernier_mot():
    pistes = piste(1, 0, 10, 300) + piste(2, 20, 90, 300) + piste(3, 100, 150, 600)
    _, designees = prolonger(pistes, [1, 3], reste_en(300))
    assert designees == [1, 2, 3]


def test_la_page_range_les_pistes_retrouvees_avec_le_joueur():
    pistes = np.array(piste(1, 0, 30, 300) + piste(2, 20, 150, 320) + piste(3, 0, 150, 700), float)
    pistes, identites = relais.reunir(pistes, {1: 1, 2: 2, 3: 3}, [1, 2])
    assert identites[1] == identites[2] == 1 and identites[3] == 3
    # La fin de la première piste n'est plus le joueur : elle a son propre numéro et sa propre identité.
    assert pistes[(pistes[:, 6] == 1), 0].max() == 19
    assert len(set(identites.values())) == 3 and set(pistes[:, 6]) == set(identites)
