"""Module 4b (indice) : numéros de maillot, pour séparer deux coéquipiers et reconnaître un joueur.

Le numéro est lu une image sur trois, quand le joueur est dégagé. Une lecture seule
peut être fausse : les lectures d'une même piste votent. Le numéro sert ensuite à
- couper une piste qui passe d'un joueur à un autre ;
- aider l'arbitre à réunir les pistes d'un même joueur, ou l'en empêcher.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import maillots, video
from .geometrie import iou

PAS = 3                 # une image lue sur trois
CHEVAUCHEMENT = 0.2     # au-delà, le numéro vu peut être celui d'un voisin
HAUTEUR_MINIMALE = 65   # pixels ; plus loin, les rayures d'un maillot sont lues comme des chiffres
MAILLOT = (0.08, 0.58)  # partie de la hauteur du joueur où se trouve le numéro
CONFIANCE = 0.6         # une lecture moins sûre ne vote pas
CONFIANCE_COUPE = 0.8
MAJORITE = 0.7          # part des votes que doit réunir le numéro retenu
RATTACHEMENT = 0.5      # « 1 » compte pour « 11 » si « 11 » est lu au moins moitié aussi souvent
VOTES_ARBITRE = 2.4     # total des confiances exigé pour que l'arbitre tienne compte du numéro
VOTES_COUPE = 3.2       # ... et, de chaque côté, pour couper une piste
PURETE = 0.8            # part moyenne des lectures d'accord avec leur côté de la coupe
POIDS_UTILISATEUR = 4   # le numéro donné par l'utilisateur vaut quatre lectures parfaites


@dataclass(frozen=True)
class Lecture:
    image: int
    piste: int
    numero: str
    confiance: float


def lire(chemin_video: Path, pistes: np.ndarray, cache: Path) -> list[Lecture]:
    """Lit les maillots des joueurs dégagés. Une boîte déjà lue n'est pas relue."""
    vues = choisir_vues(pistes)
    connus = _lire_cache(cache)
    manquantes = np.array([tuple(vue[:5]) not in connus for vue in vues], dtype=bool)
    if manquantes.any():
        a_lire = vues[manquantes]
        torses, cles = [], []
        for numero, image in enumerate(video.lire(chemin_video)):
            for vue in a_lire[a_lire[:, 0] == numero]:
                torses.append(_maillot(image, vue[1:5]))
                cles.append(tuple(vue[:5]))
        from .lecteur import Lecteur

        connus.update(zip(cles, Lecteur().lire(torses)))
        cache.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(cache, vues=np.array(list(connus)), numeros=np.array([n for n, _ in connus.values()]),
                            confiances=np.array([c for _, c in connus.values()]))
    return [Lecture(int(vue[0]), int(vue[6]), *connus[tuple(vue[:5])]) for vue in vues]


def choisir_vues(pistes: np.ndarray) -> np.ndarray:
    choisies = []
    for image in np.unique(pistes[:, 0]):
        if image % PAS:
            continue
        presents = pistes[pistes[:, 0] == image]
        for rang, ligne in enumerate(presents):
            autres = np.delete(presents, rang, axis=0)
            degage = len(autres) == 0 or iou(ligne[1:5], autres[:, 1:5]).max() < CHEVAUCHEMENT
            if degage and ligne[4] - ligne[2] >= HAUTEUR_MINIMALE:
                choisies.append(ligne)
    return np.array(choisies).reshape(-1, pistes.shape[1])


def voter(lectures: list[Lecture], minimum: float) -> str | None:
    """Numéro retenu, ou None si les lectures sont trop rares ou trop partagées."""
    votes: dict[str, float] = defaultdict(float)
    for lecture in lectures:
        if lecture.confiance >= CONFIANCE:
            votes[lecture.numero] += lecture.confiance
    # De profil, un seul chiffre est visible : « 1 » peut être une partie de « 11 ».
    for chiffre in [n for n in votes if len(n) == 1]:
        entiers = [n for n in votes if len(n) == 2 and chiffre in n]
        if entiers:
            entier = max(entiers, key=votes.__getitem__)
            if votes[entier] >= RATTACHEMENT * votes[chiffre]:
                votes[entier] += votes.pop(chiffre)
    if not votes:
        return None
    numero = max(votes, key=votes.__getitem__)
    return numero if votes[numero] >= minimum and votes[numero] >= MAJORITE * sum(votes.values()) else None


def compatibles(a: str, b: str) -> bool:
    """Vrai si les deux lectures peuvent venir du même maillot, dont un seul chiffre est parfois visible."""
    court, long = sorted((a, b), key=len)
    return court == long or (len(court) < len(long) and court in long)


def ajouter_choix(lectures: list[Lecture], piste: int, image: int, numero: str) -> list[Lecture]:
    """Ajoute le numéro donné par l'utilisateur, comme s'il avait été lu au moment du clic."""
    return lectures + [Lecture(image, piste, numero, 1.0)] * POIDS_UTILISATEUR


def renommer(lectures: list[Lecture], avant: np.ndarray, apres: np.ndarray) -> list[Lecture]:
    """Donne à chaque lecture le nouveau numéro de sa piste. `avant` et `apres` ont les mêmes lignes."""
    nouveaux = {(int(a[0]), int(a[6])): int(b[6]) for a, b in zip(avant, apres)}
    return [Lecture(l.image, nouveaux.get((l.image, l.piste), l.piste), l.numero, l.confiance) for l in lectures]


def separer(
    pistes: np.ndarray, lectures: list[Lecture], empreintes: dict[int, np.ndarray],
    couleurs: dict[int, np.ndarray] | None = None, meme_equipe: float = 0.65,
) -> tuple[np.ndarray, list[Lecture], int]:
    """Coupe les pistes qui passent d'un joueur à un autre. Renvoie aussi le nombre de coupes."""
    decoupe = _Decoupe(pistes.copy(), list(lectures))
    for piste in sorted({lecture.piste for lecture in lectures}):
        decoupe.changement_de_numero(piste)
    while decoupe.doublon(empreintes, couleurs or {}, meme_equipe):
        pass
    return decoupe.pistes, decoupe.lectures, decoupe.coupes


class _Decoupe:
    def __init__(self, pistes: np.ndarray, lectures: list[Lecture]) -> None:
        self.pistes = pistes
        self.lectures = lectures
        self.coupes = 0

    def changement_de_numero(self, piste: int) -> None:
        """Coupe la piste si ses lectures donnent un numéro, puis nettement un autre."""
        sures = sorted((l for l in self.lectures if l.piste == piste and l.confiance >= CONFIANCE_COUPE),
                       key=lambda lecture: lecture.image)
        meilleure = None
        for rang in range(2, len(sures) - 1):
            avant, apres = voter(sures[:rang], VOTES_COUPE), voter(sures[rang:], VOTES_COUPE)
            if avant is None or apres is None or compatibles(avant, apres):
                continue
            purete = (np.mean([l.numero == avant for l in sures[:rang]])
                      + np.mean([l.numero == apres for l in sures[rang:]])) / 2
            if purete > PURETE and (meilleure is None or purete > meilleure[0]):
                meilleure = purete, sures[rang - 1].image, sures[rang].image
        if meilleure is not None:
            self._couper(piste, self._contact(piste, *meilleure[1:]))

    def doublon(self, empreintes: dict[int, np.ndarray], couleurs: dict[int, np.ndarray], meme_equipe: float) -> bool:
        """Un numéro ne peut être à deux endroits dans la même équipe.

        Si une piste n'est plus lue depuis qu'une autre du même numéro est apparue, elle est
        passée sur un autre joueur : elle est coupée à son dernier contact. Même règle à rebours.
        """
        lues = defaultdict(list)
        for lecture in self.lectures:
            lues[lecture.piste].append(lecture)
        numeros = {piste: voter(l, VOTES_COUPE) for piste, l in lues.items()}
        periodes = {}
        for piste in lues:
            images = self.pistes[self.pistes[:, 6] == piste, 0]
            periodes[piste] = images.min(), images.max()
        for a, numero in sorted(numeros.items()):
            for b in sorted(numeros):
                if a == b or numero is None or numeros[b] != numero:
                    continue
                (debut_a, fin_a), (debut_b, fin_b) = periodes[a], periodes[b]
                if min(fin_a, fin_b) - max(debut_a, debut_b) < 4 or not _meme_equipe(empreintes, a, b, meme_equipe):
                    continue
                if not maillots.meme_equipe(couleurs.get(a), couleurs.get(b)):
                    continue
                images = [l.image for l in lues[a] if l.numero == numero and l.confiance >= CONFIANCE]
                if debut_a < debut_b and max(images) < debut_b:
                    coupe = self._contact(a, max(images), debut_b)
                elif fin_a > fin_b and min(images) > fin_b:
                    coupe = self._contact(a, fin_b, min(images))
                else:
                    continue
                if coupe is not None and coupe > debut_a:
                    self._couper(a, coupe)
                    return True
        return False

    def _contact(self, piste: int, apres: float, jusqua: float) -> float | None:
        """Image où un autre joueur chevauche le plus cette piste, dans ]apres, jusqua]."""
        lignes = self.pistes[(self.pistes[:, 6] == piste) & (self.pistes[:, 0] > apres) & (self.pistes[:, 0] <= jusqua)]
        if len(lignes) == 0:
            return None
        chevauchements = []
        for ligne in lignes:
            autres = self.pistes[(self.pistes[:, 0] == ligne[0]) & (self.pistes[:, 6] != piste)]
            chevauchements.append(iou(ligne[1:5], autres[:, 1:5]).max(initial=0))
        return lignes[int(np.argmax(chevauchements)), 0]

    def _couper(self, piste: int, image: float) -> None:
        nouvelle = int(self.pistes[:, 6].max()) + 1
        self.pistes[(self.pistes[:, 6] == piste) & (self.pistes[:, 0] >= image), 6] = nouvelle
        self.lectures = [
            Lecture(l.image, nouvelle, l.numero, l.confiance) if l.piste == piste and l.image >= image else l
            for l in self.lectures
        ]
        self.coupes += 1


def _meme_equipe(empreintes: dict[int, np.ndarray], a: int, b: int, minimum: float) -> bool:
    if a not in empreintes or b not in empreintes:
        return True
    centre_a, centre_b = empreintes[a].mean(axis=0), empreintes[b].mean(axis=0)
    return centre_a @ centre_b >= minimum * np.linalg.norm(centre_a) * np.linalg.norm(centre_b)


def _maillot(image: np.ndarray, boite: np.ndarray) -> np.ndarray:
    x1, y1, x2, y2 = boite
    haut, bas = (max(0, int(y1 + part * (y2 - y1))) for part in MAILLOT)
    gauche = max(0, int(x1))
    # Une copie : sinon chaque maillot garde toute son image en mémoire, plusieurs Go pour une vidéo 4K.
    return image[haut:max(haut + 1, bas), gauche:max(gauche + 1, int(x2))].copy()


def _lire_cache(cache: Path) -> dict[tuple[float, ...], tuple[str, float]]:
    if not cache.is_file():
        return {}
    with np.load(cache) as contenu:
        return {tuple(vue): (str(numero), float(confiance)) for vue, numero, confiance
                in zip(contenu["vues"], contenu["numeros"], contenu["confiances"])}
