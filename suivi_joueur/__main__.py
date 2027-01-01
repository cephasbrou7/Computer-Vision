"""Ligne de commande : python -m suivi_joueur {apercu,lancer,livrer,evaluer} configuration.yaml [autre.yaml ...]"""

from __future__ import annotations

import argparse
import shutil
import time
import traceback
from collections import Counter
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np

from . import apparence, arbitre, camera, cible, clic, config, contacts, contour, detection, evaluation, journal, maillots, moment, numeros
from . import plans, relais, rendu, silhouette, suivi, video
from .etiquette import boites_voisines

LIVRABLES = Path("livrables")
FICHIERS = ("joueur_isole.mp4", "journal.csv")  # ce que « lancer » crée et que « livrer » copie
ALARME = "a_verifier.txt"  # au rugby, moments où les suivis se contredisent
PHOTOS = 36  # nombre maximal de photos sur la planche


def _pistes(reglages: config.Config, points: list[tuple[int, tuple[float, float]]] = ()) -> np.ndarray:
    """Pistes de tous les joueurs. `points` : les clics, pour suivre aussi un joueur que le détecteur voit mal."""
    debut = time.perf_counter()
    detections = detection.detecter(reglages.video, reglages.detection, reglages.sortie / "detections.npz")
    print(f"Détection : {time.perf_counter() - debut:.1f} s. Suivi en cours…")
    debut = time.perf_counter()

    def suivre(confirmees: list[int] = ()) -> np.ndarray:
        cache = reglages.sortie / "empreintes_detections.npz"
        return suivi.raccorder(suivi.suivre(reglages.video, detections, reglages.suivi, cache, confirmees), _raccord_max(reglages),
                               coupures=plans.coupures(reglages.video))

    pistes = suivre()
    if reglages.suivi.clic_confirme:
        rangs = [cible.a_confirmer(detections, pistes, *point, reglages.suivi.confiance_nouvelle) for point in points]
        if confirmees := sorted({rang for rang in rangs if rang is not None}):
            pistes = suivre(confirmees)
    print(f"Suivi : {time.perf_counter() - debut:.1f} s, {len(np.unique(pistes[:, 6]))} pistes")
    return pistes


def _preciser(reglages: config.Config, pistes: np.ndarray, points: list[clic.Clic]) -> list[clic.Clic]:
    """Vérifie avec le contour que chaque clic désigne le bon joueur, et corrige ceux qui tombent sur un voisin."""
    if not reglages.suivi.clic_contour:
        return points
    contoureur = contour.Contoureur(reglages.contour.modele)
    precis = [clic.preciser(reglages.video, pistes, point, contoureur) for point in points]
    for ancien, nouveau in zip(points, precis):
        if ancien != nouveau:
            print(f"Clic de l'image {ancien[0]} : le contour désigne le joueur voisin, repris à l'image {nouveau[0]}")
    return precis


def _identites(reglages: config.Config, pistes: np.ndarray) -> dict[int, int]:
    if not reglages.arbitre.actif:
        return {int(piste): int(piste) for piste in np.unique(pistes[:, 6])}
    debut = time.perf_counter()
    empreintes = apparence.empreintes(reglages.video, pistes, reglages.sortie / "empreintes.npz", reglages.arbitre.apparence)
    identites = arbitre.regrouper(pistes, empreintes, reglages.arbitre, trajets=_trajets(reglages, pistes),
                                  coupures=plans.coupures(reglages.video))
    print(f"Arbitre : {time.perf_counter() - debut:.1f} s, "
          f"{len(identites)} pistes réunies en {len(set(identites.values()))} identités")
    return identites


def _trajets(reglages: config.Config, pistes: np.ndarray) -> dict[tuple[int, int], float] | None:
    """Déplacements possibles entre les pistes, si l'arbitre doit en tenir compte."""
    if not reglages.arbitre.trajet:
        return None
    matrices = camera.mouvements(reglages.video, pistes, reglages.sortie / "camera.npz")
    return camera.vraisemblance(pistes, matrices, video.infos(reglages.video).ips, plans.coupures(reglages.video))


def _verifier_contacts(
    reglages: config.Config, pistes: np.ndarray, identites: dict[int, int], choisies: list[int],
) -> tuple[np.ndarray, dict[int, int]]:
    """Vérifie par le contour les contacts des joueurs choisis, puis refait les identités."""
    if not reglages.contour.actif:
        return pistes, identites
    debut = time.perf_counter()
    cibles = {p for piste in choisies for p in arbitre.memes_pistes(identites, piste)}
    corrigees = contacts.corriger(reglages.video, pistes, reglages.contour, reglages.sortie / "contacts.npz", cibles)
    # Une correction peut révéler une nouvelle coupure : raccorder encore.
    coupures = plans.coupures(reglages.video)
    corrigees = suivi.raccorder(corrigees, _raccord_max(reglages), coupures=coupures)
    corrigees, separees = contacts.couper(reglages.video, corrigees, reglages.contour.contact, cibles)
    corrigees = suivi.raccorder(corrigees, _raccord_max(reglages), separees, coupures)
    print(f"Contour : {time.perf_counter() - debut:.1f} s, {len(separees)} pistes coupées par la couleur du maillot")
    if np.array_equal(corrigees, pistes):
        return pistes, identites
    return corrigees, _identites(reglages, corrigees)


def _utiliser_numeros(
    reglages: config.Config, pistes: np.ndarray, identites: dict[int, int], points: list[tuple[int, tuple[float, float]]] = (),
) -> tuple[np.ndarray, dict[int, int]]:
    """Lit les numéros de maillot, coupe les pistes qui changent de joueur, puis refait les identités.

    `points` désigne le joueur : s'il a un numéro dans la configuration, ce numéro sert d'indice.
    """
    if not (reglages.numeros.actif and reglages.arbitre.actif):
        return pistes, identites
    debut = time.perf_counter()
    lectures = numeros.lire(reglages.video, pistes, reglages.sortie / "numeros.npz")
    lues = sum(lecture.confiance >= numeros.CONFIANCE for lecture in lectures)
    connu = str(reglages.joueur.numero)
    if connu.isdecimal() and len(connu) <= 2:
        for image, point in points:
            lectures = numeros.ajouter_choix(lectures, cible.designer(pistes, image, point), image, connu)
    cache = reglages.sortie / "empreintes.npz"
    modele = reglages.arbitre.apparence
    empreintes = apparence.empreintes(reglages.video, pistes, cache, modele)
    couleurs = maillots.par_piste(reglages.video, pistes, apparence.choisir_vues(pistes))
    pistes, lectures, coupes = numeros.separer(pistes, lectures, empreintes, couleurs, reglages.arbitre.meme_equipe)
    if coupes:
        empreintes = apparence.empreintes(reglages.video, pistes, cache, modele)
        couleurs = maillots.par_piste(reglages.video, pistes, apparence.choisir_vues(pistes))
    reunion, origines = reglages.arbitre, {}
    if reunion.coupe_contact:
        avant = pistes
        pistes, origines = contacts.separer_aux_contacts(avant, reglages.arbitre.coupe_contact)
        # Toutes les vues servent ici : celles qui touchent la coupe disent le mieux si le joueur est resté le même.
        vecteurs = apparence.de_chaque_detection(reglages.video, avant[:, :6], reglages.sortie / "empreintes_morceaux.npz")
        empreintes = {piste: vues for piste in origines
                      if len(vues := vecteurs[(pistes[:, 6] == piste) & vecteurs.any(axis=1)])}
        reunion = replace(reunion, ressemblance=contacts.RESSEMBLANCE_MORCEAUX, ecart=reunion.ecart_morceaux)
        couleurs = {piste: couleurs[origine] for piste, origine in origines.items() if origine in couleurs}
        lectures = numeros.renommer(lectures, avant, pistes)
        print(f"Contacts : {len(origines) - len(np.unique(avant[:, 6]))} coupes")
    trajets = _trajets(reglages, pistes)
    if reunion.continuite:
        # L'avantage de continuité s'ajoute à celui du trajet : les deux sont pesés ici, plus dans l'arbitre.
        trajets = contacts.liens(origines, reunion.continuite, trajets, reunion.trajet)
        reunion = replace(reunion, trajet=1.0)
    identites = arbitre.regrouper(pistes, empreintes, reunion, lectures, couleurs, trajets,
                                  plans.coupures(reglages.video))
    print(f"Numéros : {time.perf_counter() - debut:.1f} s, {lues} lectures sûres, {coupes} pistes coupées")
    return pistes, identites


def _raccord_max(reglages: config.Config) -> int:
    return round(reglages.suivi.raccord_s * video.infos(reglages.video).ips)


def _trou_max(reglages: config.Config) -> int:
    return round(reglages.suivi.memoire_s * video.infos(reglages.video).ips)


def _points(reglages: config.Config) -> list[tuple[int, tuple[float, float]]]:
    """Les clics, avec le numéro de l'image lue. La configuration donne celui de la vidéo d'origine."""
    cadence = video.rythme(reglages.video)
    return [(cadence.lue(image), point) for image, point in reglages.cible.points]


def _nb_images(reglages: config.Config) -> int:
    # Compter en lisant : la durée annoncée par le fichier est parfois fausse.
    return sum(1 for _ in video.lire(reglages.video))


def apercu(reglages: config.Config, seconde: float | None = None) -> None:
    """Aide à choisir le joueur. Avec `seconde` : tous les joueurs suivis à ce moment, par exemple pour un rappel."""
    pistes = _pistes(reglages)
    cadence = video.rythme(reglages.video)
    ips, cadre = video.infos(reglages.video).ips, video.infos(reglages.video).cadre
    if seconde is None:
        _planche(reglages, pistes)
    numero = cadence.lue(reglages.cible.image) if seconde is None else round(seconde * ips)
    image = next((im for i, im in enumerate(video.lire(reglages.video)) if i == numero), None)
    if image is None:
        raise ValueError(f"La vidéo n'a pas d'image {reglages.cible.image}" if seconde is None else f"La vidéo s'arrête avant {seconde:g} s")
    print(f"Image {cadence.source(numero)} de la vidéo ({numero / ips:.1f} s)")
    print("piste  suivie sans coupure  dégagé  point à recopier dans la configuration")
    presentes = pistes[pistes[:, 0] == numero]
    for (_, x1, y1, x2, y2, _, piste), degage in zip(presentes, moment.degages(presentes[:, 1:5], cadre)):
        duree = np.sum(pistes[:, 6] == piste) / ips  # un joueur suivi longtemps est un choix plus sûr
        couleur = (0, 255, 0) if degage else (0, 165, 255)  # vert : bon moment pour cliquer sur lui ; orange : moment risqué
        cv2.rectangle(image, (int(x1), int(y1)), (int(x2), int(y2)), couleur, 1)
        cv2.putText(image, str(int(piste)), (int(x1), int(y1) - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.5, couleur, 2)
        print(f"{int(piste):5d}  {duree:18.1f} s  {'oui' if degage else 'non':6s}  [{(x1 + x2) / 2:.0f}, {(y1 + y2) / 2:.0f}]")
    chemin = reglages.sortie / "apercu.jpg"
    cv2.imwrite(str(chemin), image)
    print(f"Aperçu : {chemin}")


def _planche(reglages: config.Config, pistes: np.ndarray) -> None:
    """Enregistre une photo de chaque joueur au meilleur moment pour le choisir, avec ce qu'il faut recopier."""
    ips, cadre = video.infos(reglages.video).ips, video.infos(reglages.video).cadre
    vues = moment.meilleures_vues(pistes, _identites(reglages, pistes), cadre)[:PHOTOS]
    if not vues:
        print("Aucun joueur n'est jamais dégagé dans cette vidéo.")
        return
    chemin = reglages.sortie / "planche.jpg"
    cv2.imwrite(str(chemin), moment.planche(video.lire(reglages.video), vues, ips))
    print("photo  seul pendant  suivi en tout  à recopier dans la configuration")
    for rang, vue in enumerate(vues, 1):
        x1, y1, x2, y2 = vue.boite
        print(f"{rang:5d}  {vue.degage / ips:10.1f} s  {vue.suivi / ips:11.1f} s  "
              f"image: {video.rythme(reglages.video).source(vue.image)}, point: [{(x1 + x2) / 2:.0f}, {(y1 + y2) / 2:.0f}]")
    print(f"Planche : {chemin}\nUn joueur peut avoir plusieurs photos : prendre la première, où il est seul le plus longtemps.")


def _entraine(reglages: config.Config) -> config.Config:
    """Mêmes réglages, avec le détecteur du relais et un dossier à part pour ses résultats."""
    return replace(
        reglages, sortie=reglages.sortie / "relais", relais=config.Relais(),
        arbitre=replace(reglages.arbitre, coupe_contact=0.0),  # découpage étudié seulement avec le détecteur habituel
        detection=replace(reglages.detection, poids=reglages.relais.poids),
        suivi=replace(reglages.suivi, confiance_nouvelle=reglages.relais.confiance_nouvelle))


def suivre(reglages: config.Config) -> tuple[np.ndarray, list[int], list[cible.Position]]:
    """Suit le joueur choisi. Renvoie toutes les pistes, celles du joueur, puis sa position à chaque image."""
    if not reglages.relais.poids or reglages.relais.garder == "actuel":
        return _suivre_seul(reglages)
    suivis = []
    for version in (_entraine(reglages), replace(reglages, relais=config.Relais())):
        try:
            suivis.append(_suivre_seul(version))
        except ValueError as erreur:  # aucun joueur sous le clic pour ce détecteur : l'autre peut suffire
            panne = erreur
            if reglages.relais.garder == "controle" and version.sortie == reglages.sortie:
                raise  # le témoin ne montre jamais le joueur à la place du suivi habituel
    if len(suivis) < 2:
        if not suivis:
            raise panne
        return suivis[0]
    (pistes, du_joueur, principal), (autres, siennes, secours) = suivis
    if reglages.relais.garder == "controle":
        positions = relais.controler(secours, principal)
        utilisees = {p.piste for p in positions}
        return autres, [p for p in siennes if p in utilisees], positions
    if reglages.relais.alarme:
        temoins, coupe = [principal], replace(reglages.arbitre, coupe_contact=relais.COUPE_ALARME)
        try:
            temoins.append(_suivre_seul(replace(reglages, relais=config.Relais(), arbitre=coupe))[2])
        except ValueError:  # le découpage a perdu le joueur cliqué : l'alarme garde un seul témoin
            print("Alarme : le suivi découpé aux contacts n'a pas trouvé le joueur")
        _signaler(reglages, relais.desaccords(secours, temoins, video.infos(reglages.video).ips))
    ecart = int(pistes[:, 6].max()) + 1  # les numéros des deux suivis ne doivent pas se mélanger
    autres[:, 6] += ecart
    secours = [replace(p, piste=None if p.piste is None else p.piste + ecart) for p in secours]
    positions, choix = relais.relayer(principal, secours, _points(reglages)[0][0])
    # À chaque image, garder seulement les joueurs vus par le suivi utilisé.
    pistes = np.concatenate([p[choix[p[:, 0].astype(int)] == rang] for rang, p in enumerate((pistes, autres))])
    utilisees = {p.piste for p in positions}
    return pistes, [p for p in [*du_joueur, *(n + ecart for n in siennes)] if p in utilisees], positions


def _signaler(reglages: config.Config, moments: list[tuple[int, int]]) -> None:
    """Écrit les moments où les suivis se contredisent. Ils ne changent rien au suivi."""
    ips = video.infos(reglages.video).ips
    lignes = [f"de {debut / ips:.1f} à {fin / ips:.1f} s" for debut, fin in moments]
    texte = "\n".join(["Moments à vérifier dans la vidéo « actuel » : un autre suivi montre un autre endroit.", *lignes]
                      if lignes else ["Aucun désaccord entre les suivis. Regarder quand même la vidéo en entier."])
    reglages.sortie.mkdir(parents=True, exist_ok=True)
    (reglages.sortie / ALARME).write_text(texte + "\n", encoding="utf-8")


def _suivre_seul(reglages: config.Config) -> tuple[np.ndarray, list[int], list[cible.Position]]:
    points = _points(reglages)
    pistes = _pistes(reglages, points)
    points = _preciser(reglages, pistes, points)
    designees = [cible.designer(pistes, *point) for point in points]
    pistes, identites = _verifier_contacts(reglages, pistes, _identites(reglages, pistes), designees)
    pistes, identites = _utiliser_numeros(reglages, pistes, identites, points)
    # Une correction a pu changer le numéro sous le clic : le relire.
    designees = [cible.designer(pistes, *point) for point in points]
    pistes, du_joueur = cible.reprendre(pistes, identites, designees)
    return pistes, du_joueur, cible.trajectoire(
        pistes, du_joueur, _nb_images(reglages), _trou_max(reglages), video.infos(reglages.video).cadre, plans.coupures(reglages.video))


def sans_coupe(reglages: config.Config) -> config.Config:
    """Le programme habituel : mêmes réglages, sans la coupe aux contacts."""
    return replace(reglages, arbitre=replace(reglages.arbitre, coupe_contact=0.0, continuite=0.0, ecart_morceaux=0.0, garder="coupe"))


def lancer(reglages: config.Config) -> None:
    """Crée la vidéo isolée et le journal, ou une vidéo par version si `relais.garder` ou `arbitre.garder` vaut « deux »."""
    if reglages.arbitre.garder == "deux":
        return _comparer(reglages, "arbitre.garder", {"actuel": sans_coupe(reglages),
                                                      "coupe": replace(reglages, arbitre=replace(reglages.arbitre, garder="coupe"))})
    poids, garder = Path(reglages.relais.poids or ""), reglages.relais.garder
    if not reglages.relais.poids or garder != "deux":
        if reglages.relais.poids and garder in ("relais", "controle") and not poids.is_file():
            raise FileNotFoundError(f"{poids} manque : le relais a besoin de ce fichier")
        return _isoler(reglages, reglages.sortie)
    (reglages.sortie / ALARME).unlink(missing_ok=True)
    versions = {"actuel": replace(reglages, relais=config.Relais()), "relais": reglages}
    if not poids.is_file():
        print(f"{poids} manque : seule la version « actuel » est calculée")
        versions["relais"] = None
    _comparer(reglages, "relais.garder", versions)


def _comparer(reglages: config.Config, cle: str, versions: dict[str, config.Config | None]) -> None:
    """Crée une vidéo par version, dans un sous-dossier à son nom. Une version vide n'est pas calculée."""
    # Rien à rendre tant que le choix n'est pas fait : une ancienne vidéo ne doit pas passer pour la bonne.
    for dossier in (reglages.sortie, *(reglages.sortie / nom for nom in versions)):
        for nom in FICHIERS:
            (dossier / nom).unlink(missing_ok=True)
    echecs, essayees = {}, {nom: version for nom, version in versions.items() if version}
    for nom, version in essayees.items():
        print(f"Version « {nom} »")
        try:
            _isoler(version, reglages.sortie / nom)
        except ValueError as erreur:  # aucun joueur sous le clic : l'autre version peut suffire
            print(f"Version « {nom} » impossible : {erreur}")
            echecs[nom] = erreur
    if len(echecs) == len(essayees):
        raise next(iter(echecs.values()))
    if (reglages.sortie / ALARME).is_file():
        print((reglages.sortie / ALARME).read_text(encoding="utf-8").strip())
    elif reglages.relais.alarme:
        print("Alarme impossible : il faut que les deux versions trouvent le joueur")
    print(f"Regardez les vidéos, écrivez la meilleure dans {cle} ({' ou '.join(versions)}), puis relancez")


def _isoler(reglages: config.Config, dossier: Path) -> None:
    dossier.mkdir(parents=True, exist_ok=True)
    infos, cadence, coupures = video.infos(reglages.video), video.rythme(reglages.video), plans.coupures(reglages.video)
    if cadence.change:
        print(f"Vidéo ramenée à {infos.ips:.4g} images par seconde")
    if coupures:
        print("Changements de plan : " + ", ".join(f"{image / infos.ips:.1f} s" for image in coupures))
    pistes, du_joueur, positions = suivre(reglages)
    journal.ecrire(dossier / "journal.csv", positions, infos.ips, cadence)
    print("Rendu en cours…")
    debut = time.perf_counter()
    if reglages.rendu.silhouette:
        images = silhouette.silhouettes(reglages.video, positions, contour.Contoureur(reglages.contour.modele))
    else:
        images = ((image, None) for image in video.lire(reglages.video))
    rendu.rendre(images, positions, infos, dossier / "joueur_isole.mp4",
                 reglages.rendu, boites_voisines(pistes, positions), reglages.joueur, reglages.affichage, coupures)
    print(f"Rendu : {time.perf_counter() - debut:.1f} s")
    etats = Counter(p.etat.value for p in positions)
    print(f"Joueur suivi (pistes {', '.join(map(str, du_joueur))}) : " + ", ".join(f"{etat} {n}/{len(positions)}" for etat, n in etats.items()))
    print(f"Résultats dans {dossier}")


def livrer(reglages: config.Config) -> None:
    """Copie la vidéo isolée et le journal dans livrables/, seul dossier de résultats gardé par Git."""
    dossier = LIVRABLES / reglages.sortie.name
    fichiers = [reglages.sortie / nom for nom in FICHIERS]
    for fichier in fichiers:
        if not fichier.is_file():
            raise FileNotFoundError(f"{fichier} manque : lancez d'abord « lancer »")
    dossier.mkdir(parents=True, exist_ok=True)
    for fichier in fichiers:
        shutil.copyfile(fichier, dossier / fichier.name)
    print(f"Copié dans {dossier}")


def resultats(reglages: config.Config, attendus: np.ndarray) -> tuple[list[evaluation.Resultat], int]:
    """Mesure le suivi de chaque joueur annoté. Renvoie aussi le nombre d'images de la vidéo."""
    duree = _nb_images(reglages)
    if reglages.relais.poids:
        return _resultats_relais(reglages, attendus, duree), duree

    def mesurer(pistes: np.ndarray, clics: dict[int, clic.Clic]) -> list[evaluation.Resultat]:
        designees = evaluation.pistes_designees(pistes, clics)
        pistes, identites = _verifier_contacts(reglages, pistes, _identites(reglages, pistes), designees)
        pistes, identites = _utiliser_numeros(reglages, pistes, identites)
        return evaluation.evaluer_tous(
            pistes, identites, attendus, duree, _trou_max(reglages), video.infos(reglages.video).cadre, clics,
            plans.coupures(reglages.video))

    pistes, clics = _pistes(reglages), evaluation.clics(attendus)
    mesures = mesurer(pistes, clics)
    if not (reglages.suivi.clic_confirme or reglages.suivi.clic_contour):
        return mesures, duree
    # Un clic peut changer le suivi de tous les joueurs : le refaire pour ce joueur seul, comme dans « lancer ».
    detections = detection.detecter(reglages.video, reglages.detection, reglages.sortie / "detections.npz")
    for rang, mesure in enumerate(mesures):
        point = clics[mesure.joueur]
        a_refaire = reglages.suivi.clic_confirme and cible.a_confirmer(
            detections, pistes, *point, reglages.suivi.confiance_nouvelle) is not None
        propres = _pistes(reglages, [point]) if a_refaire else pistes
        precis = _preciser(reglages, propres, [point])[0]
        if a_refaire or precis != point:
            mesures[rang] = mesurer(propres, {mesure.joueur: precis})[0]
    return mesures, duree


def _resultats_relais(reglages: config.Config, attendus: np.ndarray, duree: int) -> list[evaluation.Resultat]:
    if reglages.suivi.clic_confirme or reglages.suivi.clic_contour:
        raise ValueError("Le relais ne se mesure pas encore avec suivi.clic_confirme ou suivi.clic_contour")
    clics, suivis = evaluation.clics(attendus), []
    for version in (_entraine(reglages), replace(reglages, relais=config.Relais())):
        pistes = _pistes(version)
        pistes, identites = _verifier_contacts(
            version, pistes, _identites(version, pistes), evaluation.pistes_designees(pistes, clics))
        pistes, identites = _utiliser_numeros(version, pistes, identites)
        suivis.append(evaluation.positions(pistes, identites, clics, duree, _trou_max(version),
                                           video.infos(version.video).cadre, plans.coupures(version.video)))
    if reglages.relais.garder == "controle":
        return [evaluation.mesurer(relais.controler(suivis[1][joueur], suivis[0][joueur]), attendus, joueur) for joueur in clics]
    return [evaluation.mesurer(relais.relayer(suivis[0][joueur], suivis[1][joueur], image)[0], attendus, joueur)
            for joueur, (image, _) in clics.items()]


def evaluer(reglages: config.Config, annotations: Path) -> None:
    mesures, _ = resultats(reglages, evaluation.lire_annotations(annotations))
    print("joueur  bien suivi  avant sortie du champ  transferts")
    for r in mesures:
        print(f"{r.joueur:6d}  {r.part_correcte:10.1%}  {r.part_avant_sortie:21.1%}  {r.transferts:10d}  {r.erreur}")
    if mesures:
        moyenne = np.mean([r.part_correcte for r in mesures])
        avant = np.mean([r.part_avant_sortie for r in mesures])
        print(f"Moyenne sur {len(mesures)} joueurs : {moyenne:.1%} bien suivi, "
              f"{avant:.1%} avant sortie du champ, "
              f"{sum(r.transferts for r in mesures)} transferts")


def main() -> None:
    analyseur = argparse.ArgumentParser(prog="suivi_joueur", description=__doc__)
    analyseur.add_argument("commande", choices=["apercu", "lancer", "livrer", "evaluer"])
    analyseur.add_argument("configurations", type=Path, nargs="+")
    analyseur.add_argument("--seconde", type=float, help="moment à montrer, pour « apercu » ; sinon, l'image de la configuration")
    analyseur.add_argument("--annotations", type=Path, help="fichier gt.txt, pour « evaluer »")
    arguments = analyseur.parse_args()
    if arguments.commande == "evaluer" and (arguments.annotations is None or len(arguments.configurations) > 1):
        analyseur.error("« evaluer » demande --annotations et une seule configuration")
    actions = {"apercu": lambda reglages: apercu(reglages, arguments.seconde), "lancer": lancer, "livrer": livrer,
               "evaluer": lambda reglages: evaluer(reglages, arguments.annotations)}
    echecs = executer(actions[arguments.commande], arguments.configurations)
    if echecs:
        raise SystemExit("\n".join(f"Erreur, {chemin} : {erreur or type(erreur).__name__}" for chemin, erreur in echecs.items()))


def executer(action: Callable[[config.Config], None], configurations: list[Path]) -> dict[Path, Exception]:
    """Traite les configurations à la suite. Une erreur sur une vidéo n'empêche pas de traiter les autres."""
    echecs = {}
    for chemin in configurations:
        if len(configurations) > 1:
            print(f"\n=== {chemin.stem} ===", flush=True)
        try:
            action(config.charger(chemin))
        except Exception as erreur:  # quelle que soit la panne (mémoire, ffmpeg, fichier abîmé), passer au sport suivant
            echecs[chemin] = erreur
            if not isinstance(erreur, (ValueError, FileNotFoundError)):  # panne imprévue : garder de quoi la comprendre
                traceback.print_exc()
    return echecs


if __name__ == "__main__":
    main()
