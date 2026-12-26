"""Tests sur des données fabriquées : ni modèle, ni vidéo de match nécessaires."""

import csv
from dataclasses import fields
from pathlib import Path

import numpy as np
import pytest

from suivi_joueur import apparence, arbitre, cible, config, contacts, evaluation, journal, maillots, rendu, stats, suivi, video
from suivi_joueur.__main__ import executer
from suivi_joueur.bandeau import Presentation
from suivi_joueur.cible import Etat, Position
from suivi_joueur.etiquette import Etiquette, boites_entieres, boites_lissees, cercle, images_douteuses, pieds_caches
from suivi_joueur.panneau import Bilan, Direct, Frise
from suivi_joueur.silhouette import Silhouette


def piste(numero, images, x=100.0, vitesse=2.0):
    return [(i, x + vitesse * i, 50, x + vitesse * i + 20, 100, 0.9, numero) for i in images]


@pytest.fixture
def pistes():
    vues = [i for i in range(20) if not 8 <= i <= 11]  # piste 1 masquée de 8 à 11
    return np.array(piste(1, vues) + piste(2, range(30), x=300.0), dtype=float)


def test_clic_dans_la_boite(pistes):
    assert cible.designer(pistes, 0, (110, 75)) == 1
    assert cible.designer(pistes, 0, (310, 75)) == 2


def test_clic_loin_de_tout_joueur(pistes):
    with pytest.raises(ValueError, match="Aucun joueur près"):
        cible.designer(pistes, 0, (600, 400))


def test_clic_sur_une_piste_confirmee_peu_apres():
    tardive = np.array(piste(4, range(2, 10)), dtype=float)
    assert cible.designer(tardive, 0, (110, 75)) == 4


def test_clic_prefere_le_joueur_vise_a_un_voisin_deja_suivi():
    # Le clic tombe sur la piste 4, confirmée à l'image 2 ; la piste 1 est juste à côté.
    pistes = np.array(piste(1, range(10), x=122.0) + piste(4, range(2, 10), x=96.0), dtype=float)
    assert cible.designer(pistes, 0, (110, 75)) == 4


def test_clic_dans_deux_boites_choisit_le_centre_le_plus_proche():
    proches = np.array(piste(1, [0], x=100.0) + piste(2, [0], x=110.0), dtype=float)
    assert cible.designer(proches, 0, (118, 75)) == 2


def test_etats_et_interpolation(pistes):
    positions = cible.trajectoire(pistes, [1], 30, trou_max=5)
    etats = [p.etat for p in positions]
    assert etats[:8] == [Etat.SUIVI] * 8
    assert etats[8:12] == [Etat.MASQUE] * 4
    assert etats[20:] == [Etat.PERDU] * 10
    assert positions[10].boite == pytest.approx((120, 50, 140, 100))
    assert positions[25].boite is None


def test_longue_absence_puis_reacquisition():
    pistes = np.array(piste(1, range(5)) + piste(3, range(15, 20)), dtype=float)
    etats = [p.etat for p in cible.trajectoire(pistes, [1, 3], 20, trou_max=5)]
    assert etats[5:15] == [Etat.PERDU] * 10  # trop long pour interpoler
    assert etats[15] == Etat.REACQUIS
    assert etats[16:] == [Etat.SUIVI] * 4


def test_sortie_du_champ_non_interpolee():
    """Le joueur caché au milieu de l'image est interpolé, celui qui sort au bord est perdu."""
    vues = [i for i in range(40) if not 10 <= i < 20]
    centre, bord = np.array(piste(1, vues), dtype=float), np.array(piste(1, vues, x=200.0, vitesse=0.0), dtype=float)
    assert cible.trajectoire(centre, [1], 40, trou_max=15, cadre=(640, 360))[15].etat is Etat.MASQUE
    assert cible.trajectoire(bord, [1], 40, trou_max=15, cadre=(222, 360))[15].etat is Etat.PERDU
    # Un raté de quelques images reste interpolé, même au bord.
    bref = bord[(bord[:, 0] < 5) | (bord[:, 0] >= 8)][:12]
    assert cible.trajectoire(bref, [1], 40, trou_max=15, cadre=(222, 360))[6].etat is Etat.MASQUE


def test_doute_quand_un_autre_joueur_chevauche():
    pistes = np.array(piste(1, [0, 1]) + piste(2, [1], x=105.0), dtype=float)
    etats = [p.etat for p in cible.trajectoire(pistes, [1], 2, trou_max=5)]
    assert etats == [Etat.SUIVI, Etat.DOUTE]


def vecteur(angle, vues=3):
    """Empreintes identiques ; deux joueurs se ressemblent si leurs angles sont proches."""
    return np.tile([np.cos(angle), np.sin(angle)], (vues, 1))


def regrouper(pistes, angles):
    empreintes = {numero: vecteur(angle) for numero, angle in angles.items()}
    return arbitre.regrouper(np.array(pistes, dtype=float), empreintes, config.Arbitre())


def test_arbitre_reunit_les_pistes_d_un_joueur_qui_revient():
    pistes = piste(1, range(10)) + piste(2, range(30), x=300.0) + piste(3, range(20, 30))
    identites = regrouper(pistes, {1: 0.0, 2: 1.0, 3: 0.1})
    assert arbitre.memes_pistes(identites, 1) == [1, 3]
    assert arbitre.memes_pistes(identites, 2) == [2]


def test_arbitre_ne_reunit_jamais_deux_pistes_simultanees():
    identites = regrouper(piste(1, range(10)) + piste(2, range(10), x=300.0), {1: 0.0, 2: 0.0})
    assert identites == {1: 1, 2: 2}


def test_arbitre_tolere_deux_boites_confondues_dans_un_contact():
    # La piste 2 commence avant la fin de la piste 1, au même endroit : le suivi encadre deux fois le même joueur.
    pistes = np.array(piste(1, range(20)) + piste(2, range(10, 40)), dtype=float)
    empreintes = {1: np.array([[1.0, 0.0]]), 2: np.array([[1.0, 0.0]])}
    assert arbitre.regrouper(pistes, empreintes, config.Arbitre()) == {1: 1, 2: 2}
    assert arbitre.regrouper(pistes, empreintes, config.Arbitre(recouvrement=15)) == {1: 1, 2: 1}
    ailleurs = np.array(piste(1, range(20)) + piste(2, range(10, 40), x=300.0), dtype=float)
    assert arbitre.regrouper(ailleurs, empreintes, config.Arbitre(recouvrement=15)) == {1: 1, 2: 2}


def test_une_piste_qui_change_de_maillot_est_coupee(monkeypatch):
    rouge, bleu = np.array([1.0, 0.0]), np.array([0.0, 1.0])
    pistes = np.array(piste(1, range(60)) + piste(2, range(60), x=300.0), dtype=float)
    monkeypatch.setattr(contacts.maillots, "relever", lambda chemin, p, demandes: {
        (image, numero): (0.0, bleu if numero == 1 and image >= 30 else rouge)
        for image, numeros in demandes.items() for numero in numeros})
    coupees, coupes = contacts.couper_changements(None, pistes, 0.5)
    assert coupes == 1
    assert set(coupees[coupees[:, 6] == 3, 0]) == set(range(28, 60))  # la dernière vue rouge est à l'image 27
    assert (coupees[pistes[:, 6] == 2, 6] == 2).all()


def test_arbitre_s_abstient_si_deux_candidats_se_valent():
    # Les pistes 2 et 3 reviennent ensemble et ressemblent autant à la piste 1.
    pistes = piste(1, range(10)) + piste(2, range(20, 30)) + piste(3, range(20, 30), x=300.0)
    assert regrouper(pistes, {1: 0.0, 2: 0.1, 3: -0.1}) == {1: 1, 2: 2, 3: 3}


def test_vues_choisies_loin_des_autres_joueurs():
    # La piste 2 recouvre la piste 1 sur les images paires.
    pistes = np.array(piste(1, range(16)) + piste(2, range(0, 16, 2)), dtype=float)
    vues = apparence.choisir_vues(pistes)
    assert (vues[vues[:, 6] == 1, 0] % 2 == 1).all()


def test_journal_une_ligne_par_image(tmp_path, pistes):
    journal.ecrire(tmp_path / "j.csv", cible.trajectoire(pistes, [1], 30, trou_max=5), ips=25)
    lignes = list(csv.DictReader((tmp_path / "j.csv").open(encoding="utf-8")))
    assert len(lignes) == 30
    assert lignes[5]["etat"] == "SUIVI" and lignes[5]["temps_s"] == "0.200"
    assert lignes[25]["etat"] == "PERDU" and lignes[25]["x1"] == ""


def test_cadre_reste_dans_l_image_et_garde_son_format():
    infos = video.InfosVideo(1280, 720, 25)
    positions = [Position(i, Etat.SUIVI, 1, (i * 25.0, 600.0, i * 25.0 + 30, 700.0)) for i in range(50)]
    x, y, largeur, hauteur = rendu.cadres(positions, infos, config.Rendu()).T
    assert (x >= 0).all() and (x + largeur <= 1280 + 1e-6).all()
    assert (y >= 0).all() and (y + hauteur <= 720 + 1e-6).all()
    assert largeur / hauteur == pytest.approx(16 / 9)


def test_transfert_vers_un_coequipier_est_compte():
    # Joueur 1 à gauche, joueur 2 à droite ; le suivi saute de 1 à 2 à l'image 5.
    annotations = np.array([(i, x, 0, x + 10, 20, j) for i in range(10) for j, x in ((1, 0), (2, 100))], float)
    positions = [Position(i, Etat.SUIVI, 7, (0, 0, 10, 20) if i < 5 else (100, 0, 110, 20)) for i in range(10)]
    resultat = evaluation.mesurer(positions, annotations, 1)
    assert (resultat.images, resultat.correctes, resultat.transferts) == (10, 5, 1)


def test_sortie_du_champ_mesuree_a_part():
    # Le joueur sort de 5 à 9, revient, et le suivi ne le retrouve pas.
    presences = [*range(5), *range(10, 15)]
    annotations = np.array([(i, 0, 0, 10, 20, 1) for i in presences], float)
    positions = [Position(i, Etat.SUIVI, 7, (0, 0, 10, 20)) if i < 5 else Position(i, Etat.PERDU) for i in range(15)]
    resultat = evaluation.mesurer(positions, annotations, 1)
    assert resultat.part_correcte == 0.5
    assert resultat.part_avant_sortie == 1.0


def test_configuration_refuse_une_cle_inconnue(tmp_path):
    fichier = tmp_path / "c.yaml"
    fichier.write_text("video: a.mp4\nsortie: s\nrendu: {zom: 3}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="zom"):
        config.charger(fichier)


def test_rendu_complet_sur_video_fabriquee(tmp_path, pistes):
    source, sortie = tmp_path / "source.mp4", tmp_path / "isole.mp4"
    with video.Ecrivain(source, 640, 360, 25) as ecrivain:
        for _ in range(30):
            ecrivain.ecrire(np.full((360, 640, 3), 200, np.uint8))
    reglages = config.Rendu(largeur=320, hauteur=180)
    sources = [(image, None) for image in video.lire(source)]
    rendu.rendre(sources, cible.trajectoire(pistes, [1], 30, trou_max=5), video.infos(source), sortie, reglages)
    images = list(video.lire(sortie))
    assert len(images) == 30 and images[0].shape == (180, 320, 3)
    assert images[3].max() > 180   # le joueur reste clair
    assert images[29].max() < 120  # joueur perdu : tout est assombri


def test_seule_la_silhouette_reste_claire(tmp_path):
    masque = np.zeros((60, 60), bool)
    masque[20:40, 25:35] = True
    image = np.full((360, 640, 3), 200, np.uint8)
    positions = [Position(0, Etat.SUIVI, 1, (125, 120, 135, 140))]
    reglages = config.Rendu(largeur=640, hauteur=360, zoom=100)  # cadre = image entière
    infos = video.InfosVideo(640, 360, 25)
    sortie = tmp_path / "isole.mp4"
    rendu.rendre([(image, Silhouette(masque, np.array([100, 100])))], positions, infos, sortie, reglages)
    vue = next(video.lire(sortie))
    assert vue[130, 130].min() > 180
    assert vue[130, 160].max() < 120


def suite(pistes, numero, images):
    """Boîtes d'un contour qui suivrait exactement cette piste."""
    return [pistes[(pistes[:, 6] == numero) & (pistes[:, 0] == i)][0, 1:5] for i in images]


def test_contour_repare_un_echange_entre_deux_joueurs():
    justes = np.array(piste(1, range(20)) + piste(2, range(20), x=300.0), dtype=float)
    contours = {n: suite(justes, n, range(20)) for n in (1, 2)}
    echangees = justes.copy()
    apres = echangees[:, 0] >= 10
    echangees[apres, 6] = 3 - echangees[apres, 6]
    assert contacts.appliquer_verdict(echangees, contours, debut=0) == 2
    assert (echangees == justes).all()


def test_contour_ne_change_rien_quand_le_suivi_est_juste():
    pistes = np.array(piste(1, range(20)) + piste(2, range(20), x=300.0), dtype=float)
    copie = pistes.copy()
    assert contacts.appliquer_verdict(copie, {n: suite(pistes, n, range(20)) for n in (1, 2)}, debut=0) == 0
    assert (copie == pistes).all()


def test_contour_vide_ne_conclut_rien():
    pistes = np.array(piste(1, range(20)), dtype=float)
    assert contacts.appliquer_verdict(pistes, {1: [None] * 20}, debut=0) == 0


def test_piste_volee_recoit_un_nouveau_numero():
    # La piste 1 passe sur un inconnu à l'image 10, le vrai joueur devient la piste 2.
    vraie = np.array(piste(1, range(20)), dtype=float)
    pistes = np.array(piste(1, range(10)) + piste(2, range(10, 20)) + [
        (i, 400, 50, 420, 100, 0.9, 1) for i in range(10, 20)], dtype=float)
    assert contacts.appliquer_verdict(pistes, {1: suite(vraie, 1, range(20))}, debut=0) == 1
    assert (pistes[pistes[:, 6] == 1, 0] == range(20)).all()
    assert set(pistes[pistes[:, 1] == 400, 6]) == {3}


def test_episodes_contact_et_interruption():
    pistes = np.array(piste(1, [*range(5), *range(10, 15)]) + piste(2, [2, 3], x=105.0), dtype=float)
    trouves = contacts.episodes(pistes, seuil_contact=0.3)
    assert [(e.debut, e.fin, e.joueurs) for e in trouves] == [(2, 3, (1, 2)), (4, 10, (1,))]


@pytest.mark.parametrize("panne", [FileNotFoundError("Vidéo introuvable"), RuntimeError("CUDA out of memory"), MemoryError()])
def test_un_echec_n_arrete_pas_les_autres_sports(tmp_path, panne):
    faits = []
    for nom in ("football", "rugby"):
        (tmp_path / f"{nom}.yaml").write_text(f"video: {nom}.mp4\nsortie: {nom}\n", encoding="utf-8")

    def action(reglages):
        if reglages.sortie.name == "football":
            raise panne
        faits.append(reglages.sortie.name)

    echecs = executer(action, [tmp_path / "football.yaml", tmp_path / "rugby.yaml"])
    assert faits == ["rugby"]
    assert [chemin.stem for chemin in echecs] == ["football"]


def test_etiquette_au_dessus_et_cercle_derriere_le_joueur():
    vue = np.zeros((360, 640, 3), np.uint8)
    joueur = np.zeros((360, 640), np.uint8)
    joueur[150:260, 300:340] = 255
    boite = np.array([300, 150, 340, 250])
    Etiquette("N°10", 360).dessiner(vue, boite)
    cercle(vue, boite, joueur)
    assert vue[100:150, 250:390].any()                # étiquette au-dessus de la tête
    assert vue[240:262, 270:300].any()                # cercle visible à côté des pieds
    assert not vue[160:260, 305:335].any()            # rien ne recouvre le joueur


def test_etiquette_entiere_au_bord_de_l_image():
    vue = np.zeros((360, 640, 3), np.uint8)
    Etiquette("Joueur 1", 360).dessiner(vue, np.array([0, 2, 20, 90]))
    assert vue[0].any() and vue[:, 0].any()


def test_boites_lissees_sans_glisser_pendant_une_absence():
    boites = [(0, 0, 10, 20)] * 5 + [None] * 3 + [(500, 0, 510, 20)] * 5
    positions = [Position(i, Etat.SUIVI if b else Etat.PERDU, boite=b) for i, b in enumerate(boites)]
    lissees = boites_lissees(positions, 3)
    assert lissees[6] is None
    assert lissees[4][0] == pytest.approx(0) and lissees[8][0] == pytest.approx(500)


def test_etiquette_se_releve_pour_ne_pas_cacher_un_autre_joueur():
    etiquette = Etiquette("Joueur 1", 720)
    boite = np.array([300, 300, 340, 400])
    assert etiquette.hauteur_libre(boite, np.zeros((0, 4))) == 0
    voisin = np.array([[310, 240, 350, 290]])
    levee = etiquette.hauteur_libre(boite, voisin)
    assert boite[1] - etiquette.ecart - levee <= 240  # le bandeau passe au-dessus du voisin


def test_contacts_limites_aux_joueurs_choisis():
    liste = [contacts.Episode(0, 5, (8, 9)), contacts.Episode(10, 15, (1, 2))]
    assert contacts._suivant(liste, (-1, -1, ()), {1}).joueurs == (1, 2)
    assert contacts._suivant(liste, (-1, -1, ()), {3}) is None


def test_contour_suit_seulement_les_voisins_les_plus_proches():
    foule = np.array([ligne for n in range(9) for ligne in piste(n, range(20), x=100.0 + 8 * n)], dtype=float)
    _, _, joueurs = contacts._preparer(foule, contacts.Episode(5, 8, (0, 1)))
    assert joueurs == [0, 1, 2, 3, 4]


def test_cadre_elargi_quand_le_joueur_est_perdu():
    positions = [Position(i, Etat.SUIVI, boite=(600, 300, 640, 380)) for i in range(100)]
    positions += [Position(i, Etat.PERDU) for i in range(100, 300)]
    hauteurs = rendu.cadres(positions, video.InfosVideo(1280, 720, 25.0), config.Rendu())[:, 3]
    assert hauteurs[20] == pytest.approx(240)   # zoom sur le joueur
    assert hauteurs[250] == pytest.approx(720)  # plan large


def test_raccord_au_meme_endroit():
    pistes = np.array(piste(1, range(10)) + piste(5, range(12, 20)) + piste(7, range(22, 30)) + piste(8, range(30), x=400.0), dtype=float)
    raccordees = suivi.raccorder(pistes, 5)
    assert set(raccordees[raccordees[:, 1] < 390, 6]) == {1}  # trois morceaux, un seul joueur
    assert set(raccordees[raccordees[:, 1] >= 390, 6]) == {8}


def test_pas_de_raccord_trop_tard_ou_trop_loin():
    tard = np.array(piste(1, range(10), vitesse=0) + piste(2, range(30, 40), vitesse=0), dtype=float)
    loin = np.array(piste(1, range(10)) + piste(2, range(12, 20), x=300.0), dtype=float)
    assert len(np.unique(suivi.raccorder(tard, 5)[:, 6])) == 2
    assert len(np.unique(suivi.raccorder(loin, 5)[:, 6])) == 2


def test_doute_affiche_sans_clignoter():
    etats = [Etat.SUIVI] * 20 + [Etat.DOUTE] + [Etat.SUIVI] * 12 + [Etat.MASQUE] + [Etat.SUIVI] * 20
    douteuses = images_douteuses([Position(i, etat) for i, etat in enumerate(etats)], ips=25)
    assert not douteuses[9] and douteuses[10:44].all() and not douteuses[44]


BOITE = (600, 300, 640, 400)
AUTRE = np.array([[660, 300, 700, 400]])


def presence(*suites):
    """Positions et stats à partir de suites (présent, nombre d'images, nombre de voisins)."""
    positions, voisines = [], []
    for present, duree, voisins in suites:
        for _ in range(duree):
            positions.append(Position(len(positions), Etat.SUIVI if present else Etat.PERDU, boite=BOITE if present else None))
            voisines.append(np.repeat(AUTRE, voisins, axis=0).astype(float))
    return positions, stats.calculer(positions, voisines, 25)


def poser(couche, rang):
    vue = np.zeros((720, 1280, 3), np.uint8)
    couche.poser(vue, rang)
    return vue


def test_stats_temps_et_passages():
    _, s = presence((True, 50, 0), (False, 75, 0), (True, 125, 2))
    assert s.total_s == 10 and s.visible_s == 7
    assert [(p.debut, p.fin) for p in s.passages] == [(0, 50), (125, 250)]
    assert s.plus_long.debut == 125
    assert s.temps_visible(100) == 2 and s.temps_visible(249) == 7
    assert s.parts_niveaux == pytest.approx([50 / 175, 125 / 175, 0])


def test_zone_compte_seulement_les_joueurs_proches_sur_le_terrain():
    boite = np.array(BOITE)
    autres = np.array([
        [700, 300, 740, 400],   # à côté
        [900, 300, 940, 400],   # trop loin à droite
        [610, 380, 650, 480],   # aligné à l'image, mais nettement plus près de la caméra
        [640, 370, 650, 400],   # trop petit : au fond, dans le public
    ], dtype=float)
    assert stats.dans_la_zone(boite, autres).tolist() == [autres[0].tolist()]


def test_une_detection_manquee_ne_change_pas_le_nombre_de_voisins():
    _, s = presence((True, 20, 2), (True, 2, 0), (True, 20, 2), (False, 5, 1))
    assert (s.autour[:42] == 2).all() and (s.autour[42:] == -1).all()


def test_pieds_caches_remis_a_leur_place():
    boites = [np.array([0.0, 100, 40, 200])] * 60
    boites[20:40] = [np.array([0.0, 100, 40, 150])] * 20  # jambes cachées par un autre joueur
    boites[50] = None
    douteuses = np.zeros(60, bool)
    entieres = boites_entieres(boites, douteuses, 25)
    assert entieres[30][3] == 150 and entieres[50] is None  # sans doute, il est seulement penché
    douteuses[20:40] = True
    assert boites_entieres(boites, douteuses, 25)[20][3] == 200
    bas = [b[3] for b in boites_entieres(boites, douteuses, 25, glissement_s=0.12)[:50]]
    assert bas[30] == pytest.approx(200, abs=1) and np.abs(np.diff(bas)).max() < 45


def test_pieds_caches_par_un_joueur_devant():
    boites = [np.array([100.0, 100, 140, 200])] * 3
    devant, derriere, a_cote = [110.0, 120, 150, 230], [110.0, 80, 150, 190], [135.0, 120, 175, 230]
    assert pieds_caches(boites, [np.array([b]) for b in (devant, derriere, a_cote)]).tolist() == [True, False, False]


def test_presentation_au_debut_seulement():
    joueur = config.Joueur(nom="Élodie", numero=10, equipe="Équipe blanche", coin="bas_droite")
    presentation = Presentation(joueur, 250, 25, 1280, 720)
    vue = poser(presentation, 40)
    assert vue[560:680, 640:1240].any() and not vue[:, :640].any()
    assert np.count_nonzero(poser(presentation, 1)) < np.count_nonzero(vue)  # il se déroule
    assert not poser(presentation, 125).any()


def test_bandeau_trop_long_reste_dans_l_image():
    joueur = config.Joueur(nom="Un nom vraiment très long " * 5, numero=10)
    assert Presentation(joueur, 100, 25, 1280, 720)._calque.largeur <= 1200


def test_panneau_annonce_absence_puis_retour():
    positions, s = presence((True, 50, 0), (False, 75, 0), (True, 125, 3))
    boites = [p.boite and np.array(p.boite) for p in positions]
    direct = Direct(config.Joueur(numero=10), config.Affichage(), s, boites, (0, 250), 1280, 720)
    assert direct.contenu(30) == ("present", 1, 0)
    assert direct.contenu(100) == ("absent", 2)
    assert direct.contenu(130) == ("retour", 3)
    assert direct.contenu(249) == ("present", 7, 2)


def test_panneau_s_efface_quand_le_joueur_passe_derriere():
    _, s = presence((True, 100, 0))
    ailleurs, derriere = [np.array(BOITE)] * 100, [np.array([100, 600, 140, 700])] * 100
    panneau, efface = (Direct(config.Joueur(numero=10), config.Affichage(), s, b, (0, 100), 1280, 720) for b in (ailleurs, derriere))
    assert poser(panneau, 50).max() == 255 and poser(efface, 50).max() < 60


def test_bilan_monte_s_il_cachait_le_joueur():
    _, s = presence((True, 250, 1))
    for boite, haut in ((np.array(BOITE), False), (np.array([200, 560, 240, 700]), True)):
        vue = poser(Bilan(config.Joueur(numero=10), s, [boite] * 250, 1280, 720), 249)
        assert vue[:300].any() == haut and vue[400:].any() != haut


def test_frise_verte_en_presence_et_sombre_en_absence():
    _, s = presence((True, 100, 0), (False, 100, 0))
    vue = poser(Frise(s, 1280, 720), 199)
    assert vue[718, 300, 1] > 140 and vue[718, 900].max() < 40


def test_tous_les_elements_peuvent_etre_coupes(tmp_path):
    source = tmp_path / "source.mp4"
    with video.Ecrivain(source, 640, 360, 25) as ecrivain:
        for _ in range(30):
            ecrivain.ecrire(np.full((360, 640, 3), 200, np.uint8))
    positions = [Position(i, Etat.SUIVI, 1, (300, 150, 330, 220)) for i in range(30)]
    voisines = [np.array([[340.0, 150, 370, 220]])] * 30

    def rendre(nom, joueur, affichage):
        rendu.rendre([(image, None) for image in video.lire(source)], positions, video.infos(source), tmp_path / nom,
                     config.Rendu(), voisines, joueur, affichage)
        return list(video.lire(tmp_path / nom))

    noms = [champ.name for champ in fields(config.Affichage)]
    nue = rendre("nue.mp4", None, None)
    joueur = config.Joueur(numero=10, equipe="Équipe blanche")
    assert np.array_equal(nue, rendre("coupee.mp4", joueur, config.Affichage(**dict.fromkeys(noms, False))))
    for nom in noms:
        seul = rendre("seul.mp4", joueur, config.Affichage(**(dict.fromkeys(noms, False) | {nom: True})))
        # Le joueur ne sort jamais du champ : il n'y a rien à annoncer.
        assert np.array_equal(nue, seul) == (nom == "reapparitions"), nom


def test_raccord_d_un_joueur_a_moitie_cache():
    # Cas réel du rugby : la boîte passe de 23 à 44 pixels de large en deux images.
    pistes = np.array([(0, 701, 372, 724, 402, 0.3, 1), (2, 709, 368, 754, 421, 0.5, 43)], dtype=float)
    assert set(suivi.raccorder(pistes, 30)[:, 6]) == {1}


def test_correction_refusee_si_le_retour_ne_confirme_pas():
    sur, ailleurs = np.full(10, 0.8), np.full(10, 0.1)
    assert contacts.retour_confirme({1: sur, 2: ailleurs}, piste=2, joueur=1)
    assert not contacts.retour_confirme({1: ailleurs, 2: sur}, piste=2, joueur=1)
    assert not contacts.retour_confirme({}, piste=2, joueur=1)


def test_couleur_du_maillot_soutient_la_bonne_correction():
    # Un joueur rouge (piste 1) et un bleu (piste 2) échangent leurs numéros à l'image 10.
    images, lignes = [], []
    for i in range(20):
        image = np.zeros((100, 200, 3), np.uint8)
        image[10:90, 20:60], image[10:90, 120:160] = (0, 0, 220), (220, 0, 0)
        images.append(image)
        rouge, bleu = (1, 2) if i < 10 else (2, 1)
        lignes += [(i, 20, 10, 60, 90, 0.9, rouge), (i, 120, 10, 160, 90, 0.9, bleu)]
    pistes = np.array(lignes, dtype=float)
    assert maillots.gain(images, pistes, 0, 19, 8, {2: 1, 1: 2}) > 0.9
    assert maillots.gain(images, pistes, 0, 9, 4, {2: 1, 1: 2}) < -0.9
    assert maillots.gain(images, pistes, 0, 19, 8, {7: 1}) == 0


def test_piste_coupee_quand_le_maillot_change(monkeypatch):
    # La piste 1 suit un rouge, croise la piste 2, puis suit un bleu à partir de l'image 20.
    images, lignes = [], []
    for i in range(40):
        image = np.zeros((100, 200, 3), np.uint8)
        image[10:90, 20:60] = (0, 0, 220) if i < 20 else (220, 0, 0)
        image[10:90, 140:180] = (220, 0, 0) if i < 20 else (0, 0, 220)
        images.append(image)
        lignes += [(i, 20, 10, 60, 90, 0.9, 1), (i, 30 if 15 <= i < 25 else 140, 10, 70 if 15 <= i < 25 else 180, 90, 0.9, 2)]
    monkeypatch.setattr(maillots.video, "lire", lambda chemin: iter(images))
    pistes = np.array(lignes, dtype=float)
    coupees, separees = contacts.couper(Path("x"), pistes, 0.2, {1})
    assert set(coupees[(coupees[:, 0] >= 20) & (pistes[:, 6] == 1), 6]) == {3}
    assert set(coupees[(coupees[:, 0] < 20) & (pistes[:, 6] == 1), 6]) == {1}
    assert separees == {(1, 3)}
    assert np.array_equal(suivi.raccorder(coupees, 30, separees), coupees)


def test_rappels_de_la_cible(tmp_path):
    chemin = tmp_path / "config.yaml"
    chemin.write_text("video: a.mp4\nsortie: s\ncible: {image: 3, point: [10, 20], rappels: [[90, 30, 40]]}\n")
    assert config.charger(chemin).cible.points == [(3, (10, 20)), (90, (30, 40))]
    chemin.write_text("video: a.mp4\nsortie: s\ncible: {rappels: [[90, 30]]}\n")
    with pytest.raises(ValueError, match="rappels"):
        config.charger(chemin)


def test_un_rappel_remplace_la_mauvaise_piste():
    # La piste 1 passe sur un autre joueur ; la piste 2, née à l'image 10, est la bonne suite.
    pistes = np.array([(i, 0, 0, 10, 20, 0.9, 1) for i in range(20)] + [(i, 50, 0, 60, 20, 0.5, 2) for i in range(10, 20)], dtype=float)
    reprises, du_joueur = cible.reprendre(pistes, {1: 1, 2: 2}, [1, 2])
    assert du_joueur == [1, 2]
    assert [p.piste for p in cible.trajectoire(reprises, du_joueur, 20, 5)] == [1] * 10 + [2] * 10
    assert cible.reprendre(pistes, {1: 1, 2: 1}, [1, 2])[1] == [1, 2]


def test_moments_de_la_vitrine():
    visible = np.ones(100, dtype=bool)
    visible[60:70] = False
    douteuse = np.zeros(100, dtype=bool)
    douteuse[[10, 11, 14, 15]] = True                # coupure courte : un seul moment
    autour = np.where(visible, 0, -1)
    autour[20:30], autour[40:42] = 3, 3              # le second est trop court pour être un moment
    s = stats.Stats(10.0, visible, douteuse, [stats.Passage(0, 60), stats.Passage(70, 100)], autour, None)
    assert [(m["genre"], m["debut"], m["fin"]) for m in stats.moments(s)] == [
        ("verifier", 10, 16), ("entoure", 20, 30), ("seul", 30, 60), ("absent", 60, 70), ("seul", 70, 100)]
    assert stats.bandes(s)["visible"] == [[0, 60, 1], [70, 100, 1]]
    assert stats.bandes(s)["autour"][1] == [20, 30, 2]


def test_controle_de_la_vitrine():
    pytest.importorskip("pandas")
    from scripts.controler_vitrine import classer

    joueur, autre = np.array([0.0, 0.0, 100.0, 200.0]), np.array([[90.0, 0.0, 150.0, 200.0]])
    assert classer(np.array([10.0, 10.0, 90.0, 190.0]), joueur, autre) == "bon"
    assert classer(np.array([95.0, 0.0, 150.0, 200.0]), joueur, autre) == "autre"
    assert classer(np.array([85.0, 0.0, 105.0, 200.0]), joueur, autre) == "superposes"  # la mesure ne tranche pas
    assert classer(None, joueur, autre) == "manque"
    assert classer(None, None, autre) == "hors"
    assert classer(np.array([95.0, 0.0, 150.0, 200.0]), None, autre) == "autre"


def test_part_ailleurs():
    # Le joueur 1 est absent des images 20 à 59 ; le suivi montre un autre endroit de l'image 10 à la fin.
    annotations = np.array([(i, 0, 0, 10, 20, 1) for i in [*range(20), *range(60, 70)]], dtype=float)
    pistes = np.array([(i, x, 0, x + 10, 20, 0.9, 1) for i in range(70) for x in [0 if i < 10 else 50]], dtype=float)
    resultat = evaluation.mesurer(cible.trajectoire(pistes, [1], 70, 5), annotations, 1)
    # 20 images où il est présent, et les images d'absence à plus de 10 images d'une présence (30 à 49).
    assert (resultat.correctes, resultat.ailleurs) == (10, 20 + 20)


def test_position_inconnue_ni_pour_ni_contre(tmp_path):
    chemin = tmp_path / "gt.txt"  # joueur connu de 1 à 10, perdu de vue par l'annotateur de 11 à 50
    chemin.write_text("\n".join([f"{i},1,0,0,10,20,1,1,1" for i in range(1, 11)] + [f"{i},1,0,0,0,0,0,0,0" for i in range(11, 51)]))
    pistes = np.array([(i, 0, 0, 10, 20, 0.9, 1) for i in range(10)] + [(i, 50, 0, 60, 20, 0.9, 1) for i in range(10, 50)], dtype=float)
    resultat = evaluation.mesurer(cible.trajectoire(pistes, [1], 50, 5), evaluation.lire_annotations(chemin), 1)
    assert (resultat.images, resultat.correctes, resultat.ailleurs) == (10, 10, 0)


def test_moyennes_du_banc():
    from scripts.banc_mesure import moyennes

    def ligne(passage, sport, correctes, ailleurs):
        return {"passage": passage, "sport": sport, "images": 100, "correctes": correctes, "ailleurs": ailleurs, "duree": 200}

    des_passages, des_sports = moyennes([ligne("a", "football", 100, 0), ligne("a", "football", 50, 100),
                                         ligne("b", "football", 25, 0), ligne("c", "rugby", 10, 20)])
    assert des_passages["a"] == pytest.approx((0.75, 0.25))
    assert des_sports["football"] == pytest.approx((0.5, 0.125))  # chaque passage pèse autant
    assert des_sports["rugby"] == pytest.approx((0.1, 0.1))
