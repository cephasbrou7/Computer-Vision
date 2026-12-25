"""Tests de la préparation en avance : mêmes éléments, mêmes erreurs, et arrêt propre."""

import threading

import pytest

from suivi_joueur.calcul import en_avance


def test_en_avance_garde_l_ordre():
    assert list(en_avance(range(50), 3)) == list(range(50))
    assert list(en_avance([], 3)) == []


def test_en_avance_relance_l_erreur_apres_les_elements_prets():
    def elements():
        yield 1
        raise ValueError("vidéo illisible")

    recus = en_avance(elements(), 3)
    assert next(recus) == 1
    with pytest.raises(ValueError, match="vidéo illisible"):
        next(recus)


def test_en_avance_ne_prepare_pas_plus_que_la_reserve_et_s_arrete():
    prepares, fils = [], threading.active_count()

    def elements():
        for numero in range(1000):
            prepares.append(numero)
            yield numero

    recus = en_avance(elements(), 2)
    assert next(recus) == 0
    recus.close()
    assert len(prepares) <= 5
    assert threading.active_count() == fils
