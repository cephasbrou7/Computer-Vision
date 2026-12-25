"""Vidéos inhabituelles : rythme élevé ou irrégulier, changements de plan."""

import subprocess

import cv2
import numpy as np
import pytest

from suivi_joueur import arbitre, camera, cible, config, contacts, journal, plans, rendu, suivi, video
from suivi_joueur.numeros import Lecture


def decor(graine: int, largeur: int = 900) -> np.ndarray:
    """Grande image pleine de détails, dans laquelle une caméra peut se promener."""
    hasard = np.random.default_rng(graine)
    image = np.full((360, largeur, 3), hasard.integers(40, 200, 3), np.uint8)
    for x, y, l, h in hasard.integers((0, 0, 8, 8), (largeur, 360, 70, 70), (180, 4)):
        cv2.rectangle(image, (int(x), int(y)), (int(x + l), int(y + h)), hasard.integers(0, 255, 3).tolist(), -1)
    return image


def filmer(graine: int, nombre: int, vitesse: int = 3) -> list[np.ndarray]:
    grand = decor(graine)
    return [grand[:, vitesse * i:vitesse * i + 640] for i in range(nombre)]


def enregistrer(chemin, images, ips=25.0):
    with video.Ecrivain(chemin, images[0].shape[1], images[0].shape[0], ips) as ecrivain:
        for image in images:
            ecrivain.ecrire(np.ascontiguousarray(image))
    return chemin


@pytest.mark.parametrize("ips, attendu, pas", [(25, 25, 1), (30, 30, 1), (30000 / 1001, 30000 / 1001, 1), (50, 25, 2), (60, 30, 2), (120, 30, 4)])
def test_rythme_ramene_a_30_images_par_seconde(ips, attendu, pas):
    rythme = video.choisir_rythme(ips, np.arange(200) / ips)
    assert rythme.ips == pytest.approx(attendu) and rythme.pas == pas and rythme.change == (pas > 1)


def test_rythme_arrondi_a_la_milliseconde_reste_regulier():
    assert not video.choisir_rythme(30.0, np.round(np.arange(500) / 30, 3)).change


def test_rythme_annonce_faux_est_corrige():
    assert video.choisir_rythme(1000.0, np.arange(100) / 25).ips == pytest.approx(25)


def test_rythme_irregulier():
    # Une seconde à 30 images par seconde, puis une seconde à 10.
    instants = np.concatenate([np.arange(30) / 30, 1 + np.arange(10) / 10])
    rythme = video.choisir_rythme(20.0, instants)
    assert rythme.ips == pytest.approx(30)
    assert list(rythme.choisies[:30]) == list(range(30))
    assert instants[rythme.source(45)] == pytest.approx(1.5)  # image lue 45 : 1,5 s dans les deux cas
    assert rythme.lue(35) == 45


def test_video_a_50_images_par_seconde(tmp_path):
    images = [np.full((64, 64, 3), 60 + 3 * i, np.uint8) for i in range(40)]
    chemin = enregistrer(tmp_path / "v.mp4", images, 50)
    assert video.infos(chemin).ips == pytest.approx(25)
    lues = [image.mean() for image in video.lire(chemin)]
    assert np.allclose(lues, [60 + 6 * i for i in range(20)], atol=4)
    journal.ecrire(tmp_path / "j.csv", [cible.Position(i, cible.Etat.PERDU) for i in range(20)], 25, video.rythme(chemin))
    assert (tmp_path / "j.csv").read_text(encoding="utf-8").splitlines()[4].endswith(",6")


def test_video_au_rythme_irregulier(tmp_path):
    chemin = tmp_path / "v.mkv"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=64x64:r=30:d=4", "-vf",
                    "select='lt(t,2)+not(mod(n,3))'", "-fps_mode", "vfr", str(chemin)], check=True)
    assert video.rythme(chemin).change
    assert video.infos(chemin).ips == pytest.approx(30, rel=0.02)
    assert len(list(video.lire(chemin))) == pytest.approx(118, abs=2)


def test_coupure_reconnue_et_mouvement_ignore(tmp_path):
    chemin = enregistrer(tmp_path / "v.mp4", filmer(1, 20) + filmer(2, 20))
    assert plans.coupures(chemin) == (20,)
    assert plans.coupures(enregistrer(tmp_path / "w.mp4", filmer(1, 30))) == ()


def test_flash_et_mouvement_brusque_ne_sont_pas_des_coupures(tmp_path):
    images = filmer(3, 30, vitesse=1)
    images[12] = cv2.convertScaleAbs(images[12], alpha=1, beta=70)
    images[20:] = [image[:, ::1] for image in filmer(3, 75, vitesse=1)[60:70]]  # saut de 40 pixels
    assert plans.coupures(enregistrer(tmp_path / "v.mp4", images)) == ()


def une_piste(numero, images, x=100.0):
    return [(i, x, 100.0, x + 40, 200.0, 0.9, numero) for i in images]


def test_le_suivi_repart_de_zero_apres_une_coupure(monkeypatch):
    monkeypatch.setattr(video, "infos", lambda _: video.InfosVideo(640, 360, 25.0))
    monkeypatch.setattr(video, "lire", lambda _: iter([np.zeros((360, 640, 3), np.uint8)] * 40))
    detections = np.array([ligne[:6] for ligne in une_piste(0, range(40))])
    monkeypatch.setattr(plans, "coupures", lambda _: ())
    assert len(np.unique(suivi.suivre("v", detections, config.Suivi())[:, 6])) == 1
    monkeypatch.setattr(plans, "coupures", lambda _: (20,))
    pistes = suivi.suivre("v", detections, config.Suivi())
    avant, apres = (set(pistes[choix, 6]) for choix in (pistes[:, 0] < 20, pistes[:, 0] >= 20))
    assert avant and apres and not avant & apres
    assert np.array_equal(suivi.raccorder(pistes, 25, coupures=(20,)), pistes)
    assert len(np.unique(suivi.raccorder(pistes, 25)[:, 6])) == 1


def test_apres_une_coupure_il_faut_le_meme_numero():
    pistes = np.array(une_piste(1, range(20)) + une_piste(2, range(20, 40)))
    vecteurs = {1: np.array([[1.0, 0.0]]), 2: np.array([[1.0, 0.0]])}
    lectures = [Lecture(i, piste, "7", 0.95) for piste, i in ((1, 3), (1, 6), (1, 9), (2, 24), (2, 27), (2, 30))]
    assert arbitre.regrouper(pistes, vecteurs, config.Arbitre()) == {1: 1, 2: 1}
    assert arbitre.regrouper(pistes, vecteurs, config.Arbitre(), coupures=(20,)) == {1: 1, 2: 2}
    assert arbitre.regrouper(pistes, vecteurs, config.Arbitre(), lectures, coupures=(20,)) == {1: 1, 2: 1}


def test_rien_n_est_suivi_ni_interpole_entre_deux_plans():
    pistes = np.array(une_piste(1, range(18)) + une_piste(2, range(22, 40)))
    etats = [p.etat.value for p in cible.trajectoire(pistes, [1, 2], 40, trou_max=10, coupures=(20,))]
    assert etats[17:23] == ["SUIVI", "PERDU", "PERDU", "PERDU", "PERDU", "REACQUIS"]
    assert contacts._preparer(pistes, contacts.Episode(14, 17, (1,)), (20,))[:2] == (6, 19)
    assert contacts._preparer(pistes, contacts.Episode(24, 28, (2,)), (20,))[0] == 22


def test_le_cadre_ne_glisse_pas_entre_deux_plans():
    pistes = np.array(une_piste(1, range(30)) + une_piste(2, range(30, 60), x=1500.0))
    positions = cible.trajectoire(pistes, [1, 2], 60, trou_max=10)
    infos = video.InfosVideo(1920, 1080, 25.0)
    x = rendu.cadres(positions, infos, config.Rendu(), coupures=(30,))[:, 0]
    assert np.ptp(x[:30]) < 1 and np.ptp(x[30:]) < 1 and x[30] - x[29] > 1000


def test_camera_repart_du_nouveau_plan(tmp_path):
    chemin = enregistrer(tmp_path / "v.mp4", filmer(1, 15) + filmer(2, 15))
    pistes = np.array(une_piste(1, range(15)) + une_piste(2, range(15, 30)))
    matrices = camera.mouvements(chemin, pistes, tmp_path / "c.npz")
    assert np.array_equal(matrices[15], np.eye(3)) and matrices[29][0, 2] == pytest.approx(-42, abs=3)
    assert camera.vraisemblance(pistes, matrices, 25, (15,))[1, 2] == 0
