"""Découpage aux contacts et contrôle par un second suivi."""

import numpy as np
import pytest

from suivi_joueur import __main__ as programme
from suivi_joueur import apparence, config, detection
from suivi_joueur.cible import Etat, Position
from suivi_joueur.arbitre import regrouper
from suivi_joueur.contacts import liens, separer_aux_contacts
from suivi_joueur.numeros import Lecture, renommer
from suivi_joueur.relais import controler


def piste(numero, places, debut=0):
    return [(debut + i, x, 0, x + 10, 20, 0.9, numero) for i, x in enumerate(places)]


def croisement():
    """La piste 2 vient toucher la piste 1 à l'image 10, puis repart."""
    return np.array(piste(1, [100] * 21) + piste(2, [100 - 5 * abs(i - 10) + 2 for i in range(21)]), dtype=float)


def test_chaque_piste_est_coupee_au_plus_fort_du_contact():
    pistes, origines = separer_aux_contacts(croisement(), 0.4)
    assert origines == {1: 1, 2: 2, 3: 1, 4: 2}
    assert pistes[pistes[:, 6] == 3, 0].tolist() == list(range(10, 21))
    assert pistes[:, :6].tolist() == croisement()[:, :6].tolist()


def test_sans_contact_rien_n_est_coupe():
    pistes = np.array(piste(1, [0] * 20) + piste(2, [100] * 20), dtype=float)
    assert np.array_equal(separer_aux_contacts(pistes, 0.4)[0], pistes)


def test_un_morceau_trop_court_n_est_pas_cree():
    pistes = np.array(piste(1, [0] * 20) + piste(2, [0, 0, 100, 100, 100, 100, 100]), dtype=float)
    assert separer_aux_contacts(pistes, 0.4)[1] == {1: 1, 2: 2}


def test_une_lecture_suit_son_morceau():
    avant = croisement()
    apres, _ = separer_aux_contacts(avant, 0.4)
    lectures = renommer([Lecture(3, 1, "7", 0.9), Lecture(15, 1, "7", 0.9)], avant, apres)
    assert [l.piste for l in lectures] == [1, 3]


def test_a_ressemblance_egale_deux_morceaux_de_la_meme_piste_restent_ensemble():
    pistes, origines = separer_aux_contacts(croisement(), 0.4)
    empreintes = {1: np.array([[1.0, 0.0]]), 2: np.array([[0.99, 0.141]]), 3: np.array([[0.99, 0.141]]), 4: np.array([[1.0, 0.0]])}
    reglages = config.Arbitre(ressemblance=0.7, ecart=0.0, trajet=1.0)
    assert regrouper(pistes, empreintes, reglages) == {1: 1, 2: 2, 3: 2, 4: 1}
    assert regrouper(pistes, empreintes, reglages, trajets=liens(origines, 0.06, None, 0.0)) == {1: 1, 2: 2, 3: 1, 4: 2}


def test_la_continuite_s_ajoute_au_trajet():
    trajets = {(1, 2): 1.0, (2, 1): -np.inf, (1, 3): 0.5, (3, 1): 0.0, (2, 3): 0.0, (3, 2): 0.0}
    resultat = liens({1: 1, 2: 2, 3: 1}, 0.06, trajets, 0.05)
    assert resultat[1, 2] == 0.05 and resultat[2, 1] == -np.inf and resultat[1, 3] == pytest.approx(0.085)


def test_la_continuite_seule_est_refusee(tmp_path):
    fichier = tmp_path / "c.yaml"
    fichier.write_text("video: v.mp4\nsortie: s\ncible: {image: 0, point: [1, 1]}\narbitre: {continuite: 0.06}\n")
    with pytest.raises(ValueError, match="continuite"):
        config.charger(fichier)


def suivi(*places):
    return [Position(i, Etat.PERDU) if x is None else Position(i, Etat.SUIVI, 0, (x, 0, x + 10, 20)) for i, x in enumerate(places)]


def vus(positions):
    return [p.boite is not None for p in positions]


def test_une_contradiction_durable_efface_aussi_son_debut():
    assert vus(controler(suivi(*[0] * 8), suivi(0, 50, 50, 50, 50, 50, 0, 0))) == [True] + [False] * 5 + [True] * 2


def test_une_contradiction_breve_ou_un_temoin_absent_ne_changent_rien():
    principal = suivi(*[0] * 8)
    assert controler(principal, suivi(0, 50, 50, 50, 50, 0, 50, 50)) == principal
    assert controler(principal, suivi(*[None] * 8)) == principal


def test_le_temoin_ne_montre_jamais_le_joueur_a_la_place_du_suivi():
    assert vus(controler(suivi(0, None, None), suivi(0, 0, 0))) == [True, False, False]


def reglages(tmp_path, **options):
    return config.Config(video=tmp_path / "v.mp4", sortie=tmp_path, relais=config.Relais(poids="x.pth", garder="controle"),
                         arbitre=config.Arbitre(coupe_contact=0.4), **options)


def test_le_programme_garde_le_suivi_habituel_et_le_fait_controler(tmp_path, monkeypatch):
    versions = []

    def seul(version):
        versions.append(version)
        x = 50 if version.detection.poids else 0
        return np.array(piste(0, [x] * 6), dtype=float), [0], suivi(*[0] * 6) if x == 0 else suivi(0, *[50] * 5)

    monkeypatch.setattr(programme, "_suivre_seul", seul)
    pistes, du_joueur, positions = programme.suivre(reglages(tmp_path))
    assert [v.arbitre.coupe_contact for v in versions] == [0.0, 0.4]
    assert pistes[0, 1] == 0 and vus(positions) == [True] + [False] * 5


def test_sans_le_suivi_habituel_le_temoin_ne_suffit_pas(tmp_path, monkeypatch):
    def seul(version):
        if not version.detection.poids:
            raise ValueError("personne")
        return np.array(piste(0, [0] * 6), dtype=float), [0], suivi(*[0] * 6)

    monkeypatch.setattr(programme, "_suivre_seul", seul)
    with pytest.raises(ValueError, match="personne"):
        programme.suivre(reglages(tmp_path))


def test_des_pistes_toutes_trop_courtes_ne_donnent_pas_d_empreinte(tmp_path):
    assert apparence.empreintes(tmp_path / "v.mp4", np.array(piste(1, [0] * 3), dtype=float), tmp_path / "c.npz") == {}


def test_d_autres_poids_sous_le_meme_nom_refont_la_detection(tmp_path, monkeypatch):
    monkeypatch.setattr(detection.video, "rythme", lambda _: type("R", (), {"change": False})())
    video, poids = tmp_path / "v.mp4", tmp_path / "p.pth"
    video.touch()
    poids.write_bytes(b"ancien")
    cle = detection._cle(video, config.Detection(poids=str(poids)))
    poids.write_bytes(b"nouveau")
    assert detection._cle(video, config.Detection(poids=str(poids))) != cle


def _ecrire(tmp_path, arbitre):
    chemin = tmp_path / "c.yaml"
    chemin.write_text(f"video: v.mp4\nsortie: {tmp_path / 'basketball'}\narbitre: {arbitre}\n", encoding="utf-8")
    return config.charger(chemin)


def test_deux_cree_une_video_avec_et_sans_coupe(tmp_path, monkeypatch):
    faits = []
    monkeypatch.setattr(programme, "_isoler", lambda r, dossier: faits.append((dossier.name, r.arbitre.coupe_contact, r.arbitre.continuite)))
    ancienne = tmp_path / "basketball" / "joueur_isole.mp4"
    ancienne.parent.mkdir()
    ancienne.touch()
    programme.lancer(_ecrire(tmp_path, "{coupe_contact: 0.3, continuite: 0.06, garder: deux}"))
    assert faits == [("actuel", 0.0, 0.0), ("coupe", 0.3, 0.06)]
    assert not ancienne.exists()  # rien à rendre tant que le choix n'est pas fait


def test_le_choix_garde_ou_retire_la_coupe(tmp_path):
    assert _ecrire(tmp_path, "{coupe_contact: 0.3, continuite: 0.06, garder: coupe}").arbitre.coupe_contact == 0.3
    actuel = _ecrire(tmp_path, "{coupe_contact: 0.3, continuite: 0.06, garder: actuel}").arbitre
    assert (actuel.coupe_contact, actuel.continuite) == (0.0, 0.0)
    with pytest.raises(ValueError, match="demande arbitre.coupe_contact"):
        _ecrire(tmp_path, "{garder: deux}")


def test_en_cas_de_doute_un_morceau_reste_seul():
    """Après le contact, les deux joueurs ressemblent presque autant au premier : ne pas choisir au hasard."""
    pistes, origines = separer_aux_contacts(croisement(), 0.4)
    empreintes = {1: np.array([[1.0, 0.0]]), 2: np.array([[0.995, 0.1]]), 3: np.array([[0.999, 0.045]]), 4: np.array([[1.0, 0.01]])}
    unies = liens(origines, 0.0, None, 0.0)
    assert len(set(regrouper(pistes, empreintes, config.Arbitre(ressemblance=0.7, ecart=0.0, trajet=1.0), trajets=unies).values())) == 2
    assert len(set(regrouper(pistes, empreintes, config.Arbitre(ressemblance=0.7, ecart=0.015, trajet=1.0), trajets=unies).values())) == 4


def test_l_ecart_des_morceaux_demande_la_coupe(tmp_path):
    assert _ecrire(tmp_path, "{coupe_contact: 0.3, ecart_morceaux: 0.015}").arbitre.ecart_morceaux == 0.015
    assert _ecrire(tmp_path, "{coupe_contact: 0.3, ecart_morceaux: 0.015, garder: actuel}").arbitre.ecart_morceaux == 0.0
    with pytest.raises(ValueError, match="ecart_morceaux"):
        _ecrire(tmp_path, "{ecart_morceaux: 0.015}")
