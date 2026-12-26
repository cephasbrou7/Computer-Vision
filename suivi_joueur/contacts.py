"""Module 3b : vérifie par le contour les moments où le suivi risque de se tromper.

Deux situations sont vérifiées : deux joueurs se chevauchent, ou une piste
s'interrompt puis reprend. SAM suit les joueurs concernés d'avant à après
l'épisode. Si son contour finit sur une autre piste, les numéros sont corrigés.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import maillots, plans, video
from .config import Contour
from .contour import Contoureur, boite_du_masque, coins_zone
from .geometrie import iou

MARGE = 8            # images ajoutées avant et après un épisode
DUREE_MAXIMALE = 100 # images ; au-delà, le contour dérive et ne prouve plus rien
FUSION = 15          # images ; deux contacts plus proches forment un seul épisode
VERDICT = 5          # dernières images utilisées pour conclure
IOU_VERDICT = 0.5
VOISINS = 3          # voisins les plus proches suivis en plus : le temps de calcul dépend du nombre de joueurs
MAILLOT_CHANGE = 0.6  # ressemblance des maillots sous laquelle une piste a changé de joueur
MAILLOT_VOISIN = 0.3   # avance du maillot d'un voisin à partir de laquelle la piste est coupée
GAIN_MAILLOT = 0.15  # gain de ressemblance des maillots qui suffit à confirmer une correction
PAS_MAILLOT = 3      # une image regardée sur trois pour surveiller le maillot
VUES_MAILLOT = 8     # vues comparées avant et après un changement de maillot
CACHE_MAXIMUM = 0.2  # au-delà, le maillot vu peut être celui d'un voisin
TROU = 3             # images d'interruption à partir desquelles une piste est vérifiée


@dataclass(frozen=True)
class Episode:
    debut: int
    fin: int
    joueurs: tuple[int, ...]


def corriger(
    chemin_video: Path, pistes: np.ndarray, reglages: Contour, cache: Path, cibles: set[int],
) -> np.ndarray:
    """Renvoie les pistes, avec les numéros corrigés après les échanges constatés.

    Seuls les épisodes qui concernent une piste de `cibles` sont vérifiés : inutile de
    passer du temps sur les contacts entre spectateurs.
    """
    options = repr(("aller-retour-maillot", reglages.modele, reglages.contact, VOISINS, sorted(cibles)))
    cle = hashlib.sha256(options.encode() + pistes.tobytes()).hexdigest()
    if cache.is_file():
        with np.load(cache) as contenu:
            if str(contenu["cle"]) == cle:
                return contenu["pistes"]

    coupures = plans.coupures(chemin_video)
    resultat = pistes.copy()
    memoire = _Memoire(chemin_video)
    contoureur = None
    dernier = (-1, -1, ())
    corrections = verifies = 0
    # Une correction change les numéros : les épisodes suivants sont donc recalculés.
    while (episode := _suivant(episodes(resultat, reglages.contact), dernier, cibles)) is not None:
        dernier = _ordre(episode)
        fenetre = _preparer(resultat, episode, coupures)
        if fenetre is None:
            continue
        contoureur = contoureur or Contoureur(reglages.modele)
        verifies += 1
        debut, fin, joueurs = fenetre
        images = memoire.extraire(debut, fin)
        boites = _suivre_contours(contoureur, images, resultat, debut, fin, joueurs)
        corrections += appliquer_verdict(
            resultat, boites, debut,
            lambda changes: _confirmer(contoureur, images, resultat, debut, fin, joueurs, changes))
        print(f"\rContour : {verifies} épisodes vérifiés, {corrections} corrigés", end="", flush=True)
    if verifies:
        print()
    cache.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(cache, cle=cle, pistes=resultat)
    return resultat


def episodes(pistes: np.ndarray, seuil_contact: float) -> list[Episode]:
    contacts: dict[tuple[int, int], list[int]] = {}
    for image in np.unique(pistes[:, 0]).astype(int):
        presents = pistes[pistes[:, 0] == image]
        for rang, ligne in enumerate(presents[:-1]):
            suivants = presents[rang + 1:]
            for autre in suivants[iou(ligne[1:5], suivants[:, 1:5]) >= seuil_contact]:
                paire = tuple(sorted((int(ligne[6]), int(autre[6]))))
                contacts.setdefault(paire, []).append(image)
    trouves = []
    for paire, images in contacts.items():
        for groupe in np.split(images, np.flatnonzero(np.diff(images) > FUSION) + 1):
            trouves.append(Episode(int(groupe[0]), int(groupe[-1]), paire))
    for piste in np.unique(pistes[:, 6]).astype(int):
        images = pistes[pistes[:, 6] == piste, 0].astype(int)
        for avant, apres in zip(images[:-1], images[1:]):
            if apres - avant - 1 >= TROU:
                trouves.append(Episode(int(avant), int(apres), (int(piste),)))
    return sorted(trouves, key=_ordre)


def _ordre(episode: Episode) -> tuple:
    return episode.debut, episode.fin, episode.joueurs


def _suivant(liste: list[Episode], dernier: tuple, cibles: set[int]) -> Episode | None:
    return next((e for e in liste if _ordre(e) > dernier and cibles.intersection(e.joueurs)), None)


def _preparer(
    pistes: np.ndarray, episode: Episode, coupures: tuple[int, ...] = (),
) -> tuple[int, int, list[int]] | None:
    """Choisit la fenêtre d'images et les joueurs à suivre, ou None si rien n'est vérifiable."""
    # La fenêtre reste dans le plan : après une coupure, le contour ne suit plus personne.
    bornes = (0, *coupures, int(pistes[:, 0].max()) + 1)
    rang = int(plans.plan(episode.debut, coupures))
    fin = min(episode.fin + MARGE, bornes[rang + 1] - 1)
    for debut in range(max(bornes[rang], episode.debut - MARGE), episode.debut + 1):
        presents = pistes[pistes[:, 0] == debut]
        if np.isin(episode.joueurs, presents[:, 6]).all():
            break
    else:
        return None
    if fin - debut + 1 > DUREE_MAXIMALE:
        return None
    # Ajouter les voisins : SAM distingue mieux un joueur quand il connaît ceux d'à côté.
    proches: list[tuple[float, int]] = []
    for joueur in episode.joueurs:
        x1, y1, x2, y2 = presents[presents[:, 6] == joueur][0, 1:5]
        distance = np.hypot((presents[:, 1] + presents[:, 3] - x1 - x2) / 2,
                            (presents[:, 2] + presents[:, 4] - y1 - y2) / 2)
        proches += [(ecart, int(piste)) for ecart, piste in zip(distance, presents[:, 6])
                    if ecart < 1.5 * (y2 - y1) and piste not in episode.joueurs]
    joueurs = list(episode.joueurs)
    for _, voisin in sorted(proches):
        if voisin not in joueurs and len(joueurs) < len(episode.joueurs) + VOISINS:
            joueurs.append(voisin)
    return debut, fin, sorted(joueurs)


def couper(chemin_video: Path, pistes: np.ndarray, seuil_contact: float, cibles: set[int]) -> tuple[np.ndarray, set[tuple[int, int]]]:
    """Coupe une piste de `cibles` si, après un contact, elle porte le maillot d'un voisin.

    C'est le dernier filet : le contour n'a pas vu l'échange, mais un joueur ne change pas
    d'équipe. Mieux vaut perdre le joueur que suivre un adversaire. Renvoie les pistes et
    les paires (ancienne, nouvelle) à ne pas raccorder.
    """
    a_verifier = [(max(0, e.debut - MARGE), e.fin + MARGE, piste)
                  for e in episodes(pistes, seuil_contact) for piste in e.joueurs if piste in cibles]
    voisins = [_voisins(pistes, *episode) for episode in a_verifier]
    demandes: dict[int, set[int]] = {}
    for (debut, fin, piste), proches in zip(a_verifier, voisins):
        for image in range(debut, fin + 1):
            demandes.setdefault(image, set()).update({piste}, proches)
    vues = maillots.relever(chemin_video, pistes, demandes)

    coupees, separees = pistes.copy(), set()
    for (debut, fin, piste), proches in zip(a_verifier, voisins):
        # Une coupe précédente a pu donner la suite de cette piste à un autre numéro.
        derniere = min(fin, int(coupees[coupees[:, 6] == piste, 0].max()))
        avant = maillots.moyenne(vues.get((i, piste)) for i in range(debut, min(debut + MARGE, derniere) + 1))
        apres = maillots.moyenne(vues.get((i, piste)) for i in range(fin - MARGE, derniere + 1))
        if avant is None or apres is None:
            continue
        fidelite = maillots.ressemblance(avant, apres)
        maillots_voisins = [maillots.moyenne(vues.get((i, voisin)) for i in range(debut, debut + MARGE + 1)) for voisin in proches]
        rival = max((maillots.ressemblance(m, apres) for m in maillots_voisins if m is not None), default=0.0)
        if fidelite >= MAILLOT_CHANGE or rival - fidelite < MAILLOT_VOISIN:
            continue
        fideles = [i for i in range(debut, derniere + 1) if (i, piste) in vues
                   and maillots.ressemblance(vues[i, piste][1], avant) > maillots.ressemblance(vues[i, piste][1], apres)]
        nouvelle = int(coupees[:, 6].max()) + 1
        coupees[(coupees[:, 6] == piste) & (coupees[:, 0] > max(fideles, default=debut)), 6] = nouvelle
        separees.add((piste, nouvelle))
    return coupees, separees


def couper_changements(chemin_video: Path, pistes: np.ndarray, seuil: float) -> tuple[np.ndarray, int]:
    """Coupe toute piste dont le maillot change durablement, même loin d'un contact vérifié.

    Quand un joueur sort de l'image, sa piste peut glisser sur un adversaire resté au bord. Le maillot
    est comparé avant et après chaque image ; la piste est coupée là où il change le plus.
    Renvoie les pistes et le nombre de coupes.
    """
    demandes: dict[int, set[int]] = {}
    for image, piste in pistes[pistes[:, 0] % PAS_MAILLOT == 0][:, [0, 6]].astype(int):
        demandes.setdefault(int(image), set()).add(int(piste))
    vues: dict[int, list[tuple[int, np.ndarray]]] = {}
    for (image, piste), (cache, couleurs) in sorted(maillots.relever(chemin_video, pistes, demandes).items(), key=lambda vue: vue[0]):
        if cache < CACHE_MAXIMUM:
            vues.setdefault(piste, []).append((image, couleurs))

    coupees, coupes, a_voir = pistes.copy(), 0, list(vues.items())
    while a_voir:
        piste, suite = a_voir.pop()
        fidelites = {
            rang: maillots.ressemblance(*(np.mean([c for _, c in cote], axis=0) for cote in (
                suite[max(0, rang - VUES_MAILLOT):rang], suite[rang:rang + VUES_MAILLOT])))
            for rang in range(VUES_MAILLOT // 2, len(suite) - VUES_MAILLOT // 2 + 1)}
        if not fidelites or min(fidelites.values()) >= seuil:
            continue
        rang = min(fidelites, key=fidelites.get)
        nouvelle = int(coupees[:, 6].max()) + 1
        image = _plus_cachee(coupees, piste, suite[rang - 1][0], suite[rang][0])
        coupees[(coupees[:, 6] == piste) & (coupees[:, 0] >= image), 6] = nouvelle
        coupes += 1
        a_voir += [(piste, suite[:rang]), (nouvelle, suite[rang:])]
    return coupees, coupes


def _plus_cachee(pistes: np.ndarray, piste: int, apres: int, jusqua: int) -> int:
    """Image de ]apres, jusqua] où un autre joueur chevauche le plus cette piste : c'est là qu'elle a changé de joueur."""
    lignes = pistes[(pistes[:, 6] == piste) & (pistes[:, 0] > apres) & (pistes[:, 0] <= jusqua)]
    caches = [iou(l[1:5], pistes[(pistes[:, 0] == l[0]) & (pistes[:, 6] != piste), 1:5]).max(initial=0) for l in lignes]
    return int(lignes[int(np.argmax(caches)), 0])


def _voisins(pistes: np.ndarray, debut: int, fin: int, piste: int) -> set[int]:
    """Pistes dont la boîte touche celle du joueur pendant l'épisode."""
    proches: set[int] = set()
    fenetre = pistes[(pistes[:, 0] >= debut) & (pistes[:, 0] <= fin)]
    for ligne in fenetre[fenetre[:, 6] == piste]:
        autres = fenetre[(fenetre[:, 0] == ligne[0]) & (fenetre[:, 6] != piste)]
        proches.update(autres[iou(ligne[1:5], autres[:, 1:5]) > 0, 6].astype(int).tolist())
    return proches


def _suivre_contours(
    contoureur: Contoureur, images: list[np.ndarray], pistes: np.ndarray, debut: int, fin: int, joueurs: list[int],
    a_rebours: bool = False,
) -> dict[int, list[np.ndarray | None]]:
    """Boîte du contour de chaque joueur, de `debut` à `fin`, ou de `fin` à `debut` si `a_rebours`."""
    fenetre = pistes[(pistes[:, 0] >= debut) & (pistes[:, 0] <= fin) & np.isin(pistes[:, 6], joueurs)]
    milieux = np.stack([(fenetre[:, 1] + fenetre[:, 3]) / 2, (fenetre[:, 2] + fenetre[:, 4]) / 2], axis=1)
    numeros = np.unique(fenetre[:, 0])
    # La zone suit le milieu du groupe, donc aussi le mouvement de la caméra.
    moyens = np.array([milieux[fenetre[:, 0] == n].mean(axis=0) for n in numeros])
    centres = np.stack([np.interp(np.arange(debut, fin + 1), numeros, moyens[:, c]) for c in range(2)], axis=1)
    ecart = max(np.abs(milieux - centres[fenetre[:, 0].astype(int) - debut]).max(), 0)
    rayon = int(ecart + 1.5 * np.max(fenetre[:, 4] - fenetre[:, 2]))

    if a_rebours:
        images, centres = images[::-1], centres[::-1]
    premieres = {int(l[6]): l[1:5] for l in fenetre if l[0] == (fin if a_rebours else debut)}
    masques = contoureur.suivre(images, centres, rayon, {0: premieres})
    coins = coins_zone(centres, rayon)
    return {j: [boite_du_masque(m[j], coin) for m, coin in zip(masques, coins)] for j in premieres}


def _confirmer(
    contoureur: Contoureur, images: list[np.ndarray], pistes: np.ndarray, debut: int, fin: int,
    joueurs: list[int], changes: dict[int, int],
) -> bool:
    """Demande un second avis avant de corriger, car le contour peut glisser sur un voisin.

    La couleur des maillots suffit si elle soutient nettement la correction. Sinon, le contour
    est refait à rebours : chaque piste corrigée doit revenir sur le joueur annoncé.
    """
    if maillots.gain(images, pistes, debut, fin, MARGE, changes) >= GAIN_MAILLOT:
        return True
    for depart in range(fin, fin - VERDICT, -1):
        if np.isin(list(changes), pistes[pistes[:, 0] == depart, 6]).all():
            break
    else:
        return False
    concernes = sorted({*joueurs, *changes})
    boites = _suivre_contours(contoureur, images[:depart - debut + 1], pistes, debut, depart, concernes, a_rebours=True)
    return all(
        retour_confirme(_accords(pistes, boites[piste][::-1], debut), piste, joueur)
        for piste, joueur in changes.items())


def retour_confirme(accords: dict[int, np.ndarray], piste: int, joueur: int) -> bool:
    """Vrai si, au début de l'épisode, le contour parti de `piste` se trouve sur `joueur`."""
    debut = {numero: np.nansum(scores[:VERDICT]) / VERDICT for numero, scores in accords.items()}
    return debut.get(joueur, 0.0) >= IOU_VERDICT and debut[joueur] > debut.get(piste, 0.0)


def appliquer_verdict(
    pistes: np.ndarray, boites: dict[int, list[np.ndarray | None]], debut: int,
    confirmer: Callable[[dict[int, int]], bool] = lambda changes: True,
) -> int:
    """Corrige `pistes` sur place à partir des boîtes de contour. Renvoie le nombre de corrections."""
    duree = len(next(iter(boites.values())))
    accords = {joueur: _accords(pistes, suite, debut) for joueur, suite in boites.items()}
    nouveaux: dict[int, int] = {}  # numéro actuel -> joueur réel, d'après le contour
    for joueur, accord in accords.items():
        fin = {piste: np.nansum(scores[-VERDICT:]) / VERDICT for piste, scores in accord.items()}
        if not fin:
            continue
        piste = max(fin, key=fin.get)
        # Une piste étrangère à l'épisode n'est crédible que si elle est née pendant celui-ci.
        nee_pendant = pistes[pistes[:, 6] == piste, 0].min() > debut
        if fin[piste] >= IOU_VERDICT and (piste in boites or nee_pendant):
            if piste in nouveaux:
                return 0  # deux contours sur la même piste : aucune conclusion possible
            nouveaux[piste] = joueur
    changes = {piste: joueur for piste, joueur in nouveaux.items() if piste != joueur}
    if not changes or not confirmer(changes):
        return 0

    origine = pistes[:, 6].copy()
    suivant = int(origine.max()) + 1
    for piste, joueur in changes.items():
        coupe = debut + _debut_echange(accords[joueur].get(joueur), accords[joueur][piste], duree)
        pistes[(origine == piste) & (pistes[:, 0] >= coupe), 6] = joueur
        if joueur not in nouveaux:
            # La suite de l'ancienne piste n'appartient à personne de connu : nouveau numéro.
            pistes[(origine == joueur) & (pistes[:, 0] >= coupe), 6] = suivant
            suivant += 1
    return len(changes)


def _accords(pistes: np.ndarray, suite: list[np.ndarray | None], debut: int) -> dict[int, np.ndarray]:
    """IoU entre un contour et chaque piste, image par image (nan : piste ou contour absent)."""
    accords: dict[int, np.ndarray] = {}
    for rang, boite in enumerate(suite):
        presents = pistes[pistes[:, 0] == debut + rang]
        if boite is None or len(presents) == 0:
            continue
        for piste, score in zip(presents[:, 6].astype(int), iou(boite, presents[:, 1:5])):
            accords.setdefault(piste, np.full(len(suite), np.nan))[rang] = score
    return accords


def _debut_echange(ancien: np.ndarray | None, nouveau: np.ndarray, duree: int) -> int:
    """Premier rang à partir duquel le contour colle durablement à la nouvelle piste."""
    ancien = np.zeros(duree) if ancien is None else np.nan_to_num(ancien)
    fidele = np.flatnonzero(ancien > np.nan_to_num(nouveau))
    return int(fidele[-1]) + 1 if len(fidele) else 0


class _Memoire:
    """Donne des tranches d'images en lisant la vidéo une seule fois."""

    def __init__(self, chemin_video: Path) -> None:
        self._images: Iterator[np.ndarray] = video.lire(chemin_video)
        self._gardees: dict[int, np.ndarray] = {}
        self._suivante = 0

    def extraire(self, debut: int, fin: int) -> list[np.ndarray]:
        # Les épisodes sont triés, et une fenêtre commence au plus MARGE images avant le sien.
        for numero in [n for n in self._gardees if n < debut - MARGE]:
            del self._gardees[numero]
        while self._suivante <= fin:
            image = next(self._images)
            if self._suivante >= debut - MARGE:
                self._gardees[self._suivante] = image
            self._suivante += 1
        return [self._gardees[n] for n in range(debut, fin + 1)]
