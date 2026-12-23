"""Tests de l'entraînement du modèle d'apparence sur des images fabriquées, sans poids ni réseau."""

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import entrainer_apparence as entrainement  # noqa: E402
import preparer_joueurs as preparation  # noqa: E402

from suivi_joueur.reconnaissance import Reseau  # noqa: E402


@pytest.fixture
def vignettes(tmp_path):
    hasard = np.random.default_rng(0)
    lignes = []
    for joueur in range(6):
        for instant in range(1, 301, 6):
            image = hasard.integers(0, 255, (80, 40, 3), np.uint8)
            lignes.append((preparation.compresser(image), f"m_c001/{joueur}", "m_c001", "m", instant, 0.0))
    chemin = tmp_path / "sportsmot.npz"
    preparation.ecrire(chemin, lignes)
    return entrainement.Vignettes(chemin)


def test_un_lot_ne_depend_que_du_pas(vignettes):
    with ThreadPoolExecutor(2) as lecteurs:
        premier, noms = entrainement.composer({"sportsmot": vignettes}, 1, 7, lecteurs)
        second, _ = entrainement.composer({"sportsmot": vignettes}, 1, 7, lecteurs)
    assert premier.shape == (24, 3, 256, 128)  # 6 joueurs, 4 vues
    assert torch.equal(premier, second)
    assert len(noms[0].unique()) == 6


def test_la_perte_ignore_un_autre_extrait_du_meme_match():
    vecteurs = torch.nn.functional.normalize(torch.randn(6, 8, generator=torch.Generator().manual_seed(0)), dim=1)
    joueur, groupe = torch.tensor([0, 0, 1, 1, 2, 2]), torch.tensor([0, 0, 0, 0, 1, 1])
    memes_matchs = torch.zeros(6, dtype=torch.long)
    seul = entrainement.perte(vecteurs[:4], joueur[:4], groupe[:4], memes_matchs[:4])
    autre = entrainement.perte(vecteurs[4:], joueur[4:], groupe[4:], memes_matchs[4:])
    ensemble = entrainement.perte(vecteurs, joueur, groupe, memes_matchs)
    assert ensemble.item() == pytest.approx((4 * seul.item() + 2 * autre.item()) / 6, abs=1e-5)


def test_noter_un_modele_parfait_puis_un_modele_aveugle(vignettes):
    rangs, cles = entrainement.questions(vignettes)
    parfait = np.eye(6)[[joueur for _, _, joueur in cles]]
    note = entrainement.noter(parfait, cles, vignettes.noms_groupes)
    assert note["reconnus"] == note["sures"] == 1
    aveugle = np.random.default_rng(0).normal(size=(len(rangs), 32))
    assert entrainement.noter(aveugle, cles, vignettes.noms_groupes)["reconnus"] < 0.5


def test_economiser_la_memoire_ne_change_pas_l_apprentissage():
    torch.manual_seed(0)
    reseau = Reseau("tiny").train()
    images = torch.randn(4, 3, 256, 128)
    gradients = []
    for economie in (False, True):
        reseau.economie = economie
        reseau.zero_grad()
        reseau(images)[:, 0].sum().backward()
        gradients.append(reseau.swin.layers[2].blocks[0].mlp.fc1.weight.grad.clone())
    assert torch.allclose(*gradients, atol=1e-6)


def test_les_extraits_reserves_sont_ecartes():
    assert preparation.pour_comparer("v_ITo3sCnpw_k_c010")
    for reserve in ("v_ITo3sCnpw_k_c011", "v_BgwzTUxJaeU_c012", "v_00HRwkvvjtQ_c001", "v_i2_L4qquVg0_c006"):
        assert not preparation.pour_comparer(reserve)
