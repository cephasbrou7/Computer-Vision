"""Relais entre deux suivis : qui garde la main, et quand l'autre prend la suite."""

from types import SimpleNamespace

import numpy as np
import pytest

from suivi_joueur import __main__ as programme
from suivi_joueur import config
from suivi_joueur.cible import Etat, Position
from suivi_joueur.relais import desaccords, relayer


def suivi(*places):
    """Un joueur à l'abscisse donnée à chaque image ; None : perdu."""
    return [Position(i, Etat.PERDU) if x is None else Position(i, Etat.SUIVI, 0, (x, 0, x + 10, 20)) for i, x in enumerate(places)]


def abscisses(positions):
    return [None if p.boite is None else p.boite[0] for p in positions]


def test_le_secours_continue_quand_le_principal_perd_le_joueur():
    positions, choix = relayer(suivi(0, 0, None, None), suivi(1, 1, 1, 1), 0)
    assert abscisses(positions) == [0, 0, 1, 1]
    assert choix.tolist() == [0, 0, 1, 1]


def test_le_secours_est_ignore_s_il_montrait_un_autre_joueur():
    positions, _ = relayer(suivi(0, 0, None), suivi(100, 100, 100), 0)
    assert abscisses(positions) == [0, 0, None]


def test_le_suivi_actif_garde_la_main_en_cas_de_desaccord():
    positions, _ = relayer(suivi(0, 0, 0), suivi(0, 50, 50), 0)
    assert abscisses(positions) == [0, 0, 0]


def test_le_relais_marche_aussi_avant_le_clic_et_dans_les_deux_sens():
    positions, _ = relayer(suivi(None, 0, 0, None, 1), suivi(2, 2, 2, 2, None), 2)
    assert abscisses(positions) == [2, 0, 0, 2, 1]


def test_le_secours_commence_si_le_principal_ne_voit_personne_au_clic():
    positions, _ = relayer(suivi(None, None), suivi(3, 3), 0)
    assert abscisses(positions) == [3, 3]


@pytest.fixture
def isoles(monkeypatch):
    """Retient les versions demandées au lieu de faire le calcul."""
    faits = []
    monkeypatch.setattr(programme, "_isoler", lambda reglages, dossier: faits.append((dossier.name, bool(reglages.relais.poids))))
    return faits


def reglages(sortie, garder, poids="absent.pth"):
    return config.Config(video=sortie / "v.mp4", sortie=sortie, relais=config.Relais(poids=str(sortie / poids), garder=garder))


def test_deux_cree_une_version_de_chaque_et_retire_l_ancienne_video(tmp_path, isoles):
    (tmp_path / "rugby.pth").touch()
    (tmp_path / "joueur_isole.mp4").touch()
    programme.lancer(reglages(tmp_path, "deux", "rugby.pth"))
    assert isoles == [("actuel", False), ("relais", True)]
    assert not (tmp_path / "joueur_isole.mp4").exists()


def test_sans_le_fichier_des_poids_seule_la_version_actuelle_est_faite(tmp_path, isoles):
    programme.lancer(reglages(tmp_path, "deux"))
    assert isoles == [("actuel", False)]
    programme.lancer(reglages(tmp_path, "actuel"))
    with pytest.raises(FileNotFoundError, match="absent.pth"):
        programme.lancer(reglages(tmp_path, "relais"))


def test_l_alarme_liste_les_desaccords_durables_et_reunit_les_proches():
    habituel = suivi(*[0] * 40)
    temoin = suivi(*[0] * 5, *[50] * 6, *[0] * 3, *[50] * 6, *[0] * 10, *[50] * 4, *[None] * 6)
    assert desaccords(habituel, [temoin], 10) == [(5, 20)]  # le dernier écart dure 4 images : trop court
    assert desaccords(habituel, [habituel, habituel], 10) == []
    assert desaccords(habituel, [habituel, temoin], 10) == [(5, 20)]  # un seul témoin suffit


@pytest.mark.parametrize("alarme", [True, False])
def test_l_alarme_utilise_les_deux_temoins_sans_changer_le_suivi(tmp_path, monkeypatch, alarme):
    pistes = np.array([[i, 0, 0, 10, 20, 0.9, 0] for i in range(30)], dtype=float)
    monkeypatch.setattr(programme.video, "infos", lambda _: SimpleNamespace(ips=10.0))
    monkeypatch.setattr(programme, "_points", lambda _: [(0, (5, 10))])
    faits = []

    def seul(version):
        faits.append(version.arbitre.coupe_contact)
        if version.sortie != tmp_path:
            return pistes.copy(), [0], suivi(*[0] * 3, *[50] * 7, *[0] * 20)  # détecteur entraîné
        return pistes.copy(), [0], suivi(*[0] * 20, *[90 if version.arbitre.coupe_contact else 0] * 10)

    monkeypatch.setattr(programme, "_suivre_seul", seul)
    choix = reglages(tmp_path, "deux")
    choix.relais.alarme = alarme
    _, _, positions = programme.suivre(choix)
    assert abscisses(positions) == [0] * 3 + [50] * 7 + [0] * 20  # le relais, comme sans alarme
    assert faits == ([0, 0, 0.4] if alarme else [0, 0])
    fichier = tmp_path / "a_verifier.txt"
    assert fichier.exists() == alarme
    if alarme:
        assert fichier.read_text(encoding="utf-8").splitlines()[1:] == ["de 0.3 à 1.0 s", "de 2.0 à 3.0 s"]
