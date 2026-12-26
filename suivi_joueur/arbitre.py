"""Module 4b : arbitre d'identité, qui recolle les pistes d'un même joueur.

Un joueur qui sort du champ revient avec un nouveau numéro de piste. L'arbitre
réunit les pistes qui se ressemblent, en commençant par la paire la plus sûre.
Tous les joueurs sont traités ensemble : une piste déjà attribuée à un
coéquipier ne peut plus être confondue avec la cible.

Trois règles évitent les erreurs :
- deux pistes visibles en même temps sont forcément deux joueurs différents ;
- si un autre joueur ressemble presque autant, l'arbitre s'abstient ;
- après un changement de plan, la ressemblance ne suffit plus : il faut le même numéro de maillot.

Quand les numéros de maillot sont lisibles, ils passent avant la ressemblance :
le même numéro dans la même équipe réunit deux pistes, deux numéros différents l'interdisent.
"""

from __future__ import annotations

import itertools
from collections import defaultdict
from dataclasses import dataclass

import numpy as np

from . import maillots, numeros, plans
from .config import Arbitre
from .geometrie import part_commune

CHEVAUCHEMENT_TOLERE = 3  # images ; deux pistes d'un joueur peuvent se croiser brièvement
CONFONDUES = 0.6          # part commune de deux boîtes qui peuvent encadrer le même joueur


@dataclass
class _Groupe:
    pistes: list[int]
    periodes: list[tuple[int, int]]  # (première, dernière image) de chaque piste
    vecteurs: np.ndarray
    lectures: list[numeros.Lecture]
    couleurs: list[np.ndarray]  # maillot de chaque piste, quand il a été vu

    @property
    def centre(self) -> np.ndarray:
        moyenne = self.vecteurs.mean(axis=0)
        return moyenne / np.linalg.norm(moyenne)

    @property
    def maillot(self) -> np.ndarray | None:
        return np.mean(self.couleurs, axis=0) if self.couleurs else None


def regrouper(
    pistes: np.ndarray, empreintes: dict[int, np.ndarray], reglages: Arbitre, lectures: list[numeros.Lecture] = (),
    couleurs: dict[int, np.ndarray] | None = None, trajets: dict[tuple[int, int], float] | None = None,
    coupures: tuple[int, ...] = (),
) -> dict[int, int]:
    """Associe chaque piste à une identité, nommée d'après la plus ancienne piste du groupe.

    `trajets` dit, pour deux pistes, si un joueur a pu aller de la fin de l'une au début de l'autre (voir camera.py).
    `coupures` : changements de plan (voir plans.py).
    """
    lues = defaultdict(list)
    for lecture in lectures:
        lues[lecture.piste].append(lecture)
    groupes = []
    for piste in np.unique(pistes[:, 6]).astype(int):
        if piste in empreintes:
            images = pistes[pistes[:, 6] == piste, 0]
            groupes.append(_Groupe([piste], [(int(images.min()), int(images.max()))], empreintes[piste], lues[piste],
                                   [couleurs[piste]] if couleurs and piste in couleurs else []))

    distinctes = _distinctes(pistes, groupes, reglages.recouvrement)

    while (paire := _meilleure_paire(groupes, reglages, trajets, coupures, distinctes)) is not None:
        i, j = paire
        a, b = groupes[i], groupes.pop(j)  # i < j, donc l'indice i reste valable
        a.pistes += b.pistes
        a.periodes += b.periodes
        a.vecteurs = np.concatenate([a.vecteurs, b.vecteurs])
        a.lectures = a.lectures + b.lectures
        a.couleurs = a.couleurs + b.couleurs

    identites = {int(piste): int(piste) for piste in np.unique(pistes[:, 6])}
    for groupe in groupes:
        for piste in groupe.pistes:
            identites[piste] = min(groupe.pistes)
    return identites


def memes_pistes(identites: dict[int, int], piste: int) -> list[int]:
    """Toutes les pistes qui ont la même identité que celle-ci."""
    return sorted(p for p, identite in identites.items() if identite == identites[piste])


def _meilleure_paire(
    groupes: list[_Groupe], reglages: Arbitre, trajets: dict[tuple[int, int], float] | None, coupures: tuple[int, ...],
    distinctes: set[tuple[int, int]],
) -> tuple[int, int] | None:
    if len(groupes) < 2:
        return None
    centres = np.stack([g.centre for g in groupes])
    ressemblance = centres @ centres.T
    simultanes = np.array([[_simultanes(a, b, distinctes) for b in groupes] for a in groupes])
    np.fill_diagonal(simultanes, False)
    possible = ressemblance.copy()
    if trajets and reglages.trajet:
        possible += reglages.trajet * np.array([[_trajet(a, b, trajets) for b in groupes] for a in groupes])
    possible = np.where(simultanes, -1.0, possible.clip(-1.0))
    np.fill_diagonal(possible, -1.0)  # un groupe ne se réunit pas avec lui-même
    interdites = _tenir_compte_des_numeros(possible, ressemblance, simultanes, groupes, reglages.meme_equipe)
    if coupures:
        plans_vus = [{int(plans.plan(debut, coupures)) for debut, _ in g.periodes} for g in groupes]
        separes = np.array([[not (a & b) for b in plans_vus] for a in plans_vus])
        interdites |= separes & (possible <= 1)  # au-dessus de 1 : même numéro et même équipe

    for rang in np.argsort(-possible, axis=None):
        i, j = sorted(map(int, np.unravel_index(rang, possible.shape)))
        if possible[i, j] < reglages.ressemblance:
            return None
        if interdites[i, j]:
            continue
        # Rivaux : ceux qui pourraient prendre la place de i ou de j dans cette paire. Un rival qui
        # porte un autre numéro compte aussi : il montre que l'apparence ne suffit pas à trancher.
        rivaux_de_i = possible[j][simultanes[i]]
        rivaux_de_j = possible[i][simultanes[j]]
        rival = max(rivaux_de_i.max(initial=-1.0), rivaux_de_j.max(initial=-1.0))
        if possible[i, j] - rival >= reglages.ecart:
            return i, j
    return None


def _tenir_compte_des_numeros(
    possible: np.ndarray, ressemblance: np.ndarray, simultanes: np.ndarray, groupes: list[_Groupe], meme_equipe: float,
) -> np.ndarray:
    """Avance les paires au même numéro dans `possible`. Renvoie les paires interdites."""
    interdites = np.zeros_like(simultanes)
    lus = [numeros.voter(g.lectures, numeros.VOTES_ARBITRE) for g in groupes]
    for i in range(len(groupes)):
        for j in range(len(groupes)):
            if i == j or simultanes[i, j] or lus[i] is None or lus[j] is None:
                continue
            if lus[i] == lus[j]:
                meme_maillot = maillots.meme_equipe(groupes[i].maillot, groupes[j].maillot)
                if ressemblance[i, j] >= meme_equipe and meme_maillot:
                    possible[i, j] = ressemblance[i, j] + 1  # passe avant toutes les paires sans numéro commun
            elif not numeros.compatibles(lus[i], lus[j]):
                interdites[i, j] = True
    return interdites


def _distinctes(pistes: np.ndarray, groupes: list[_Groupe], recouvrement: int) -> set[tuple[int, int]]:
    """Paires de pistes visibles en même temps, donc forcément deux joueurs.

    Dans un contact, le suivi pose parfois deux boîtes sur le même joueur : la nouvelle piste commence avant la
    fin de l'ancienne. `recouvrement` tolère ces quelques images, si les deux boîtes restent confondues.
    """
    paires = set()
    for a, b in itertools.combinations(groupes, 2):  # à ce stade, une piste par groupe
        (debut_a, fin_a), (debut_b, fin_b) = a.periodes[0], b.periodes[0]
        duree = min(fin_a, fin_b) - max(debut_a, debut_b) + 1
        if duree <= CHEVAUCHEMENT_TOLERE:
            continue
        i, j = a.pistes[0], b.pistes[0]
        if duree > recouvrement or not _confondues(pistes[pistes[:, 6] == i], pistes[pistes[:, 6] == j]):
            paires |= {(i, j), (j, i)}
    return paires


def _confondues(a: np.ndarray, b: np.ndarray) -> bool:
    _, dans_a, dans_b = np.intersect1d(a[:, 0], b[:, 0], return_indices=True)
    separees = sum(part_commune(a[i, 1:5], b[j:j + 1, 1:5])[0] < CONFONDUES for i, j in zip(dans_a, dans_b))
    return separees <= CHEVAUCHEMENT_TOLERE


def _simultanes(a: _Groupe, b: _Groupe, distinctes: set[tuple[int, int]]) -> bool:
    return any((i, j) in distinctes for i in a.pistes for j in b.pistes)


def _trajet(a: _Groupe, b: _Groupe, trajets: dict[tuple[int, int], float]) -> float:
    """Le trajet le moins vraisemblable parmi ceux qu'il faudrait croire pour réunir ces deux groupes."""
    if a is b:
        return 0.0
    ordre = sorted((periode, piste, groupe is a) for groupe in (a, b) for periode, piste in zip(groupe.periodes, groupe.pistes))
    return min(trajets[avant[1], apres[1]] for avant, apres in zip(ordre, ordre[1:]) if avant[2] != apres[2])
