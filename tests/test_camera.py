"""Mouvement de la caméra et trajets possibles entre deux pistes."""

import cv2
import numpy as np
import pytest

from suivi_joueur import arbitre, camera, config


def piste(numero, images, x, y=200.0):
    return [[i, x, y, x + 20, y + 40, 0.9, numero] for i in images]


def empreintes(angles):
    return {n: np.array([[np.cos(a), np.sin(a)]]) for n, a in angles.items()}


def fixe(images=100):
    return np.repeat(np.eye(3)[None], images, axis=0)


def test_un_trajet_trop_long_est_impossible():
    pistes = np.array(piste(1, range(10), 100) + piste(2, range(35, 60), 110) + piste(3, range(35, 60), 600))
    trajets = camera.vraisemblance(pistes, fixe(), 25.0)
    assert trajets[1, 2] > 0.8           # une seconde plus tard, presque au même endroit
    assert trajets[1, 3] == -np.inf      # une seconde pour parcourir douze fois sa taille


def test_le_mouvement_de_la_camera_est_retire():
    matrices = fixe()
    matrices[35:, 0, 2] = 500            # la caméra a tourné : tout le décor est décalé de 500 pixels
    pistes = np.array(piste(1, range(10), 100) + piste(2, range(35, 60), 600))
    assert camera.vraisemblance(pistes, matrices, 25.0)[1, 2] == pytest.approx(1.0)


def test_un_mouvement_inconnu_ne_dit_rien():
    matrices = fixe()
    matrices[20:] = np.nan
    pistes = np.array(piste(1, range(10), 100) + piste(2, range(35, 60), 600))
    assert camera.vraisemblance(pistes, matrices, 25.0)[1, 2] == 0.0


def test_le_trajet_departage_deux_coequipiers_semblables():
    pistes = np.array(piste(1, range(10), 100) + piste(2, range(35, 60), 110) + piste(3, range(35, 60), 600))
    vecteurs, trajets = empreintes({1: 0.0, 2: 0.1, 3: -0.1}), camera.vraisemblance(pistes, fixe(), 25.0)
    assert arbitre.regrouper(pistes, vecteurs, config.Arbitre(), trajets=trajets) == {1: 1, 2: 2, 3: 3}  # poids nul : ignoré
    assert arbitre.regrouper(pistes, vecteurs, config.Arbitre(trajet=0.1), trajets=trajets) == {1: 1, 2: 1, 3: 3}


def test_le_mouvement_est_retrouve_dans_une_video(tmp_path):
    decor = cv2.GaussianBlur(np.random.default_rng(0).integers(0, 255, (300, 500, 3), np.uint8), (0, 0), 3)
    decor = cv2.normalize(decor, None, 0, 255, cv2.NORM_MINMAX)
    chemin = tmp_path / "video.avi"
    sortie = cv2.VideoWriter(str(chemin), cv2.VideoWriter_fourcc(*"MJPG"), 25, (320, 240))
    for i in range(10):
        sortie.write(decor[20:260, 4 * i:4 * i + 320])
    sortie.release()
    pistes = np.array(piste(1, range(10), 100, 100.0))
    matrices = camera.mouvements(chemin, pistes, tmp_path / "camera.npz")
    assert matrices[-1][:2, 2] == pytest.approx([-36, 0], abs=1)
    assert np.array_equal(camera.mouvements(chemin, pistes, tmp_path / "camera.npz"), matrices)  # relu du cache
