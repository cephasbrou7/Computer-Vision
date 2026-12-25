"""Tests du suivi qui compare aussi l'apparence des joueurs, sur des boîtes fabriquées, sans réseau."""

import numpy as np
import pytest

from suivi_joueur import apparence, config, suivi, video

ROUGE, BLEU = np.array([1, 0], np.float32), np.array([0, 1], np.float32)


def _croisement() -> tuple[np.ndarray, np.ndarray]:
    """Le rouge s'arrête à droite, puis le détecteur le manque pendant que le bleu arrive à sa place."""
    lignes, vecteurs = [], []
    for image in range(20):
        if image < 10:
            lignes.append((image, 100, 100, 140, 200, 0.9))
            vecteurs.append(ROUGE)
        elif image >= 12:
            lignes += [(image, 105, 100, 145, 200, 0.9), (image, 75, 100, 115, 200, 0.9)]
            vecteurs += [BLEU, ROUGE]
    return np.array(lignes, np.float32), np.array(vecteurs)


@pytest.fixture
def sans_video(monkeypatch):
    monkeypatch.setattr(video, "infos", lambda _: video.InfosVideo(320, 240, 25.0))
    monkeypatch.setattr(video, "lire", lambda _: iter([np.zeros((240, 320, 3), np.uint8)] * 20))


def _piste_a(pistes: np.ndarray, image: int, x1: float) -> int:
    return int(pistes[(pistes[:, 0] == image) & (pistes[:, 1] == x1), 6][0])


def test_apparence_garde_le_bon_joueur_quand_un_autre_prend_sa_place(sans_video, monkeypatch, tmp_path):
    detections, vecteurs = _croisement()
    monkeypatch.setattr(apparence, "de_chaque_detection", lambda *_: vecteurs)
    seule = suivi.suivre("video", detections, config.Suivi())
    assert _piste_a(seule, 19, 105) == _piste_a(seule, 5, 100)  # la position seule choisit le bleu
    avec = suivi.suivre("video", detections, config.Suivi(apparence=True), tmp_path / "e.npz")
    assert _piste_a(avec, 19, 75) == _piste_a(avec, 5, 100)
    assert _piste_a(avec, 19, 105) != _piste_a(avec, 5, 100)


def test_apparence_demande_un_cache_et_botsort(sans_video, tmp_path):
    detections, _ = _croisement()
    with pytest.raises(ValueError, match="cache"):
        suivi.suivre("video", detections, config.Suivi(apparence=True))
    with pytest.raises(ValueError, match="botsort"):
        suivi.suivre("video", detections, config.Suivi(methode="bytetrack", apparence=True), tmp_path / "e.npz")


def test_empreinte_nulle_quand_un_autre_joueur_cache_la_vue(monkeypatch, tmp_path):
    detections = np.array([(0, 0, 0, 40, 100, 0.9), (0, 5, 0, 45, 100, 0.9), (0, 200, 0, 240, 100, 0.9)], np.float32)
    appels = []

    def encoder(_video, vues, _poids):
        appels.append(len(vues))
        return np.ones((len(vues), 2), np.float32)

    monkeypatch.setattr(apparence, "_encoder", encoder)
    for _ in range(2):  # la seconde fois, tout vient du cache
        vecteurs = apparence.de_chaque_detection("video", detections, tmp_path / "e.npz")
        assert vecteurs.tolist() == [[0, 0], [0, 0], [1, 1]]
    assert appels == [1]
