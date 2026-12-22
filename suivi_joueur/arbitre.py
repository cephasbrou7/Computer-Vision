"""Module 4b : arbitre d'identité, qui recolle les pistes d'un même joueur.

Un joueur qui sort du champ revient avec un nouveau numéro de piste. L'arbitre
réunit les pistes qui se ressemblent, en commençant par la paire la plus sûre.
Tous les joueurs sont traités ensemble : une piste déjà attribuée à un
coéquipier ne peut plus être confondue avec la cible.

Deux règles évitent les erreurs :
- deux pistes visibles en même temps sont forcément deux joueurs différents ;
- si un autre joueur ressemble presque autant, l'arbitre s'abstient.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .config import Arbitre

CHEVAUCHEMENT_TOLERE = 3  # images ; deux pistes d'un joueur peuvent se croiser brièvement


@dataclass
class _Groupe:
    pistes: list[int]
    periodes: list[tuple[int, int]]  # (première, dernière image) de chaque piste
    vecteurs: np.ndarray

    @property
    def centre(self) -> np.ndarray:
        moyenne = self.vecteurs.mean(axis=0)
        return moyenne / np.linalg.norm(moyenne)


def regrouper(pistes: np.ndarray, empreintes: dict[int, np.ndarray], reglages: Arbitre) -> dict[int, int]:
    """Associe chaque piste à une identité, nommée d'après la plus ancienne piste du groupe."""
    groupes = []
    for piste in np.unique(pistes[:, 6]).astype(int):
        if piste in empreintes:
            images = pistes[pistes[:, 6] == piste, 0]
            groupes.append(_Groupe([piste], [(int(images.min()), int(images.max()))], empreintes[piste]))

    while (paire := _meilleure_paire(groupes, reglages)) is not None:
        i, j = paire
        a, b = groupes[i], groupes.pop(j)  # i < j, donc l'indice i reste valable
        a.pistes += b.pistes
        a.periodes += b.periodes
        a.vecteurs = np.concatenate([a.vecteurs, b.vecteurs])

    identites = {int(piste): int(piste) for piste in np.unique(pistes[:, 6])}
    for groupe in groupes:
        for piste in groupe.pistes:
            identites[piste] = min(groupe.pistes)
    return identites


def memes_pistes(identites: dict[int, int], piste: int) -> list[int]:
    """Toutes les pistes qui ont la même identité que celle-ci."""
    return sorted(p for p, identite in identites.items() if identite == identites[piste])


def _meilleure_paire(groupes: list[_Groupe], reglages: Arbitre) -> tuple[int, int] | None:
    if len(groupes) < 2:
        return None
    centres = np.stack([g.centre for g in groupes])
    ressemblance = centres @ centres.T
    simultanes = np.array([[_simultanes(a, b) for b in groupes] for a in groupes])
    np.fill_diagonal(simultanes, False)
    possible = np.where(simultanes, -1.0, ressemblance)
    np.fill_diagonal(possible, -1.0)  # un groupe ne se réunit pas avec lui-même

    for rang in np.argsort(-possible, axis=None):
        i, j = sorted(map(int, np.unravel_index(rang, possible.shape)))
        if possible[i, j] < reglages.ressemblance:
            return None
        # Rivaux : ceux qui pourraient prendre la place de i ou de j dans cette paire.
        rivaux_de_i = possible[j][simultanes[i]]
        rivaux_de_j = possible[i][simultanes[j]]
        rival = max(rivaux_de_i.max(initial=-1.0), rivaux_de_j.max(initial=-1.0))
        if possible[i, j] - rival >= reglages.ecart:
            return i, j
    return None


def _simultanes(a: _Groupe, b: _Groupe) -> bool:
    return any(
        min(fin_a, fin_b) - max(debut_a, debut_b) + 1 > CHEVAUCHEMENT_TOLERE
        for debut_a, fin_a in a.periodes
        for debut_b, fin_b in b.periodes
    )
