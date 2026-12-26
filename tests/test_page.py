"""Tests de la page web sur des données fabriquées : aucun modèle n'est chargé."""

import json
import threading
import urllib.error
import urllib.request

import cv2
import numpy as np
import pytest

from suivi_joueur import cible, journal, stats, video
from suivi_joueur.cible import Etat
from suivi_joueur.page import exemples
from suivi_joueur.page.matchs import Match, decouper_passages
from suivi_joueur.page.questions import Reponse, Suivi, Vue, absences, appliquer, depuis_dictionnaire, en_dictionnaire, poser, rappeler
from suivi_joueur.page.serveur import Atelier, creer

IPS = 25


def piste(numero, images, x=100.0, vitesse=2.0):
    return [(i, x + vitesse * i, 50, x + vitesse * i + 20, 100, 0.9, numero) for i in images]


def suivi(lignes, angles, identites=None, nb_images=100):
    """`angles` donne l'apparence de chaque piste ; un couple change d'apparence à l'image 50."""
    pistes = np.array(lignes, dtype=float)
    vues = pistes[::5]
    angle = [angles[p] if not isinstance(angles[p], tuple) else angles[p][int(i >= 50)] for i, p in vues[:, [0, 6]]]
    vecteurs = np.stack([np.cos(angle), np.sin(angle)], axis=1)
    numeros = {int(p): int(p) for p in np.unique(pistes[:, 6])} | (identites or {})
    return Suivi(pistes, numeros, 1, vues, vecteurs, IPS, nb_images)


@pytest.fixture
def perdu():
    # Le joueur 1 disparaît à l'image 40 ; les pistes 3 et 4 apparaissent ensuite. La 2 est toujours là.
    lignes = piste(1, range(40)) + piste(2, range(100), x=500) + piste(3, range(60, 100)) + piste(4, range(60, 100), x=300)
    return suivi(lignes, {1: 0.0, 2: 0.1, 3: 0.3, 4: 0.5})


def test_absence_propose_les_pistes_libres_les_plus_ressemblantes(perdu):
    [question] = poser(perdu, [])
    assert (question.genre, question.debut, question.fin) == ("absence", 39, 100)
    assert [c.ressemblance for c in question.candidats] == pytest.approx([np.cos(0.3), np.cos(0.5)])
    assert not any(c.propose for c in question.candidats)


def test_reponse_a_une_absence(perdu):
    [question] = poser(perdu, [])
    reponses = [Reponse(question, question.candidats[1].vue)]
    assert appliquer(perdu, reponses)[1] == [1, 4]
    assert poser(perdu, reponses) == []


def test_aucun_ne_change_rien_et_ne_repose_pas_la_question(perdu):
    [question] = poser(perdu, [])
    reponses = [Reponse(question, None)]
    assert appliquer(perdu, reponses)[1] == [1]
    assert poser(perdu, reponses) == []


def test_rappel_d_un_joueur_perdu_que_le_programme_ne_reconnait_pas():
    # La piste 2 est le joueur, mais elle ne lui ressemble pas : aucune question n'est posée.
    s = suivi([*piste(1, range(40)), *piste(2, range(60, 100)), *piste(3, range(100), x=400)], {1: 0, 2: 1.5, 3: 1.5})
    assert poser(s, []) == [] and absences(s, []) == [(40, 99)]
    choix = Vue(80, tuple(s.pistes[(s.pistes[:, 0] == 80) & (s.pistes[:, 6] == 2)][0, 1:5]))
    rappel = Reponse(rappeler(s, [], choix), choix)
    assert appliquer(s, [rappel])[1] == [1, 2]
    assert absences(s, [rappel]) == []
    autre = Vue(80, tuple(s.pistes[(s.pistes[:, 0] == 80) & (s.pistes[:, 6] == 3)][0, 1:5]))
    with pytest.raises(ValueError, match="en même temps"):
        rappeler(s, [], autre)


def test_retour_incertain_peut_etre_corrige():
    lignes = piste(1, range(40)) + piste(3, range(60, 100)) + piste(4, range(60, 100), x=300)
    hesitant = suivi(lignes, {1: 0.0, 3: 0.6, 4: 0.7}, identites={3: 1})
    [question] = poser(hesitant, [])
    assert question.genre == "retour"
    assert [c.propose for c in question.candidats] == [True, False]
    assert appliquer(hesitant, [Reponse(question, question.candidats[0].vue)])[1] == [1, 3]
    assert appliquer(hesitant, [Reponse(question, question.candidats[1].vue)])[1] == [1, 4]
    assert appliquer(hesitant, [Reponse(question, None)])[1] == [1]


def test_retour_certain_ne_donne_pas_de_question():
    lignes = piste(1, range(40)) + piste(3, range(60, 100))
    assert poser(suivi(lignes, {1: 0.0, 3: 0.1}, identites={3: 1}), []) == []


def test_echange_pendant_un_contact():
    # Les pistes 1 et 2 se croisent vers l'image 50, et leurs apparences s'échangent.
    lignes = piste(1, range(100), x=0, vitesse=2) + piste(2, range(100), x=200, vitesse=-2)
    echange = suivi(lignes, {1: (0.0, 1.0), 2: (1.0, 0.0)})
    [question] = poser(echange, [])
    assert question.genre == "contact"
    pistes, du_joueur = appliquer(echange, [Reponse(question, question.candidats[1].vue)])
    positions = cible.trajectoire(pistes, du_joueur, 100, trou_max=20)
    assert positions[20].boite[0] == 40        # avant : piste 1
    assert positions[90].boite[0] == 20        # après : suite de la piste 2
    assert all(p.etat != Etat.PERDU for p in positions)


def test_contact_sans_echange_ne_donne_pas_de_question():
    lignes = piste(1, range(100), x=0, vitesse=2) + piste(2, range(100), x=200, vitesse=-2)
    assert poser(suivi(lignes, {1: 0.0, 2: 1.0}), []) == []


def test_question_enregistree_puis_relue(perdu):
    [question] = poser(perdu, [])
    assert depuis_dictionnaire(json.loads(json.dumps(en_dictionnaire(question)))) == question


def test_suivi_enregistre_puis_relu(perdu, tmp_path):
    perdu.enregistrer(tmp_path / "suivi.npz")
    assert poser(Suivi.lire(tmp_path / "suivi.npz"), []) == poser(perdu, [])


def test_passages():
    etats = ["PERDU"] * 10 + ["SUIVI"] * 40 + ["PERDU"] * 5 + ["DOUTE"] * 40 + ["PERDU"] * 50 + ["SUIVI"] * 5
    # La petite absence ne coupe pas, et les 5 dernières images sont trop courtes pour un passage.
    assert decouper_passages(etats, IPS) == [(10, 94)]


def test_la_fiche_et_la_video_donnent_la_meme_duree_a_verifier(tmp_path):
    etats = [Etat.SUIVI] * 40 + [Etat.DOUTE] * 2 + [Etat.SUIVI] * 30 + [Etat.PERDU] * 30 + [Etat.MASQUE] * 5 + [Etat.SUIVI] * 20
    positions = [cible.Position(i, e, 1, None if e == Etat.PERDU else (0, 0, 10, 20), 0.9) for i, e in enumerate(etats)]
    fiche = Match.creer(tmp_path, "m.mp4")
    fiche.noter(extrait={"ips": IPS})
    journal.ecrire(fiche.dossier / "journal.csv", positions, IPS)
    filmees = stats.calculer(positions, None, IPS)
    assert fiche.bilan()["a_verifier"] == pytest.approx(filmees.douteuse_s)
    assert fiche.bilan()["visible"] == pytest.approx(filmees.visible_s)
    assert fiche.bilan()["bandes"]["autour"] == []  # voisins inconnus : la bande est cachée
    assert [m["genre"] for m in fiche.bilan()["moments"]] == [m["genre"] for m in stats.moments(filmees)]


@pytest.fixture
def match(tmp_path):
    """Vidéo de 3 s où la largeur du carré blanc donne le numéro de l'image."""
    with video.Ecrivain(tmp_path / "v.mp4", 320, 180, IPS) as ecrivain:
        for numero in range(75):
            image = np.zeros((180, 320, 3), np.uint8)
            cv2.rectangle(image, (0, 40), (4 * numero, 140), (255, 255, 255), -1)
            ecrivain.ecrire(image)
    nouveau = Match.creer(tmp_path / "page", "match.mp4")
    (tmp_path / "v.mp4").replace(nouveau.source)
    nouveau.analyser_source()
    return nouveau


def test_extrait_et_image_exacte(match):
    match.decouper(1.0, 1.0)
    assert match.etat["extrait"]["images"] == 25
    lues = list(video.lire(match.extrait))
    for numero in (0, 7, 24):
        # L'image montrée à l'utilisateur doit être celle que le programme analyse.
        assert np.abs(match.image(numero).astype(int) - lues[numero]).max() == 0
        assert (match.image(numero)[90, :, 0] > 128).sum() == pytest.approx(4 * (25 + numero), abs=4)


def test_moment_telecharge_et_image_de_la_liste(match, tmp_path):
    match.decouper(0, 3)
    assert match.affiche().shape == (360, 640, 3)
    (match.dossier / "joueur_isole.mp4").write_bytes(match.extrait.read_bytes())
    recu = tmp_path / "moment.mp4"
    recu.write_bytes(match.moment(0, 75))
    assert len(list(video.lire(recu))) == 75
    recu.write_bytes(match.moment(60, 70))  # trop court : un peu de vidéo autour, sans dépasser la fin
    images = list(video.lire(recu))
    assert len(images) == 75 - (60 - 32)
    assert (images[0][90, :, 0] > 128).sum() == pytest.approx(4 * 28, abs=6)
    with pytest.raises(ValueError, match="n'existe pas"):
        match.moment(70, 90)


def test_fichier_qui_n_est_pas_une_video(tmp_path):
    faux = Match.creer(tmp_path, "notes.txt")
    faux.source.write_text("bonjour")
    with pytest.raises(ValueError, match="pas une vidéo"):
        faux.analyser_source()


def test_configuration_ecrite_a_partir_du_formulaire(match, tmp_path):
    from suivi_joueur import config
    from suivi_joueur.page.__main__ import RACINE

    match.decouper(0, 2)
    match.demander_suivi(RACINE / "configs", {
        "sport": "handball", "image": 3, "point": [10, 20], "contour": False,
        "joueur": {"nom": "Aya", "numero": "7", "coin": "bas_droite", "inconnu": "x"}})
    reglages = config.charger(match.dossier / "config.yaml")
    assert (reglages.joueur.nom, reglages.joueur.coin) == ("Aya", "bas_droite")
    assert reglages.cible.point == (10, 20) and not reglages.rendu.silhouette
    assert reglages.suivi.confiance_forte == 0.3  # réglage propre au handball

    choix = {a["cle"]: a["actif"] for a in match.affichages()}
    match.changer_affichages({"frise": not choix["frise"], "inconnu": True})
    assert {a["cle"]: a["actif"] for a in match.affichages()} == choix | {"frise": not choix["frise"]}
    # Le choix reste quand on suit un autre joueur du même match.
    match.demander_suivi(RACINE / "configs", {"sport": "handball", "image": 5, "point": [30, 20]})
    assert config.charger(match.dossier / "config.yaml").affichage.frise is not choix["frise"]

    with pytest.raises(ValueError, match="sport"):
        match.demander_suivi(RACINE / "configs", {"sport": "../football", "image": 0, "point": [0, 0]})


def test_exemples_corriges_de_deux_joueurs_du_meme_match(match, perdu, tmp_path):
    match.decouper(0, 3)
    [question] = poser(perdu, [])
    question.reference.image = 10
    for candidat in question.candidats:
        candidat.vue.image = 60
    for point in ([10, 20], [90, 20]):
        match.noter(sport="football", cible={"image": 0, "point": point}, reponses=[])
        match.repondre(question, question.candidats[0].vue)
        exemples.enregistrer(tmp_path / "exemples", match, question, question.candidats[0].vue)
    fiches = [json.loads(f.read_text()) for f in sorted((tmp_path / "exemples").glob("*.json"))]
    assert [f["bonne_reponse"] for f in fiches] == ["candidat-1", "candidat-1"]
    assert all((tmp_path / "exemples" / i["fichier"]).is_file() for f in fiches for i in f["images"].values())
    exemples.retirer(tmp_path / "exemples", match, 1)
    assert len(list((tmp_path / "exemples").glob("*.json"))) == 1  # l'autre joueur garde le sien


@pytest.fixture
def serveur(tmp_path):
    from suivi_joueur.page.__main__ import RACINE

    page = creer(Atelier(tmp_path / "page", RACINE / "configs"), "127.0.0.1", 0)
    threading.Thread(target=page.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{page.server_port}"
    page.shutdown()


def demander(url, corps=None, **entetes):
    requete = urllib.request.Request(url, data=corps, headers=entetes)
    try:
        with urllib.request.urlopen(requete) as reponse:
            return reponse.status, reponse.read(), reponse.headers
    except urllib.error.HTTPError as erreur:
        return erreur.code, erreur.read(), erreur.headers


def test_page_et_depot_d_une_video(serveur, match):
    assert demander(serveur)[0] == 200
    code, corps, _ = demander(f"{serveur}/api/matchs?nom=finale.mp4", match.source.read_bytes(), **{"X-Page": "1"})
    etat = json.loads(corps)
    assert (code, etat["phase"], etat["nom"]) == (200, "extrait", "finale.mp4")
    lien = f"{serveur}/api/matchs/{etat['id']}"
    code, corps, _ = demander(f"{lien}/extrait", b'{"debut": 0, "duree": 2}', **{"X-Page": "1"})
    assert (code, json.loads(corps)["phase"]) == (200, "choisir")
    code, corps, entetes = demander(f"{lien}/extrait.mp4", Range="bytes=10-19")
    assert (code, len(corps), entetes["Content-Range"].split("/")[0]) == (206, 10, "bytes 10-19")
    # Rien n'est resté d'une vidéo refusée.
    assert demander(f"{serveur}/api/matchs?nom=x", b"bonjour", **{"X-Page": "1"})[0] == 400
    noms = [m["nom"] for m in json.loads(demander(f"{serveur}/api/matchs")[1])["matchs"]]
    assert sorted(noms) == ["finale.mp4", "match.mp4"]  # le second vient de la préparation du test


def test_demandes_refusees(serveur):
    assert demander(f"{serveur}/api/matchs?nom=x", b"x")[0] == 403               # formulaire d'un autre site
    assert demander(f"{serveur}/api/matchs", Host="site-pirate.example")[0] == 403
    assert demander(f"{serveur}/api/matchs/..%2F..%2Fetc")[0] == 404
    assert demander(f"{serveur}/api/matchs/20260101-000000-abcd")[0] == 404


def test_un_joueur_mal_vu_n_est_propose_que_si_le_clic_suffit_a_le_suivre(tmp_path):
    configurations = tmp_path / "configs"
    configurations.mkdir()
    for sport, confirme in (("football", True), ("rugby", False)):
        (configurations / f"{sport}.yaml").write_text(
            f"video: v.mp4\nsortie: s\ndetection: {{seuil: 0.25}}\nsuivi: {{clic_confirme: {str(confirme).lower()}}}\n")
    assert Atelier(tmp_path / "page", configurations).seuils() == {"football": 0.25, "rugby": 0.4}


def test_page_du_rendu(tmp_path):
    from scripts.page_rendu import ecrire_page, emballer

    assert emballer("rugby/a.mp4", b"\x00abc") == 'deballer("rugby/a.mp4","AGFiYw==");\n'
    assert ecrire_page(tmp_path) == []
    for sport, exemple in (("rugby", True), ("football", False)):
        dossier = tmp_path / "page" / sport
        dossier.mkdir(parents=True)
        fiche = {"sport": sport, "type": "</script>", "note": "", "exemple": exemple}
        (dossier / "fiche.json").write_text(json.dumps(fiche), encoding="utf-8")
    assert ecrire_page(tmp_path) == ["football", "rugby"]
    page = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert page.count("</script>") == 1  # un nom d'équipe ne peut pas fermer le script
    assert "Vidéos fournies pour le projet : football." in page and "vidéos d'exemple" in page
    assert not [lien for lien in ('src="', "url(numero", "url(figtree", 'href="vitrine', 'href="matchs', 'id="analyser"') if lien in page]
