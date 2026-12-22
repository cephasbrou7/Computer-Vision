"""Module 4a : empreintes d'apparence, pour comparer des pistes entre elles.

OSNet transforme l'image d'un joueur en un vecteur ; deux vues du même joueur
donnent des vecteurs proches. Quelques vues bien choisies par piste suffisent,
ce qui garde un temps de calcul raisonnable.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import supervision as sv

from . import video
from .calcul import precision_rapide
from .geometrie import iou

ENCODEUR = "osnet_x1_0_sportsmot"  # entraîné sur du football, du basketball et du volleyball
VUES_PAR_PISTE = 8
LONGUEUR_MINIMALE = 5  # images ; une piste plus courte ne donne pas d'empreinte fiable


def empreintes(chemin_video: Path, pistes: np.ndarray, cache: Path) -> dict[int, np.ndarray]:
    """Renvoie, pour chaque piste, une matrice (vues, dimension) de vecteurs normés.

    Les vues sont dans l'ordre du temps.
    """
    vues = choisir_vues(pistes)
    connus = _lire_cache(cache)
    # Une vue ne dépend que de l'image et de la boîte : corriger un numéro de piste ne la recalcule pas.
    manquantes = np.array([_cle(vue) not in connus for vue in vues], dtype=bool)
    if manquantes.any():
        for vue, vecteur in zip(vues[manquantes], _encoder(chemin_video, vues[manquantes])):
            connus[_cle(vue)] = vecteur
        cache.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(cache, encodeur=ENCODEUR, vues=np.array(list(connus)), vecteurs=np.stack(list(connus.values())))
    vecteurs = np.stack([connus[_cle(vue)] for vue in vues])
    return {int(piste): vecteurs[vues[:, 6] == piste] for piste in np.unique(vues[:, 6])}


def choisir_vues(pistes: np.ndarray) -> np.ndarray:
    """Choisit des vues réparties dans le temps, où le joueur est dégagé et net."""
    chevauchement = np.zeros(len(pistes))
    for image in np.unique(pistes[:, 0]):
        lignes = np.flatnonzero(pistes[:, 0] == image)
        for ligne in lignes:
            autres = lignes[lignes != ligne]
            if len(autres):
                chevauchement[ligne] = iou(pistes[ligne, 1:5], pistes[autres, 1:5]).max()
    qualite = pistes[:, 5] - 2 * chevauchement

    choisies = []
    for piste in np.unique(pistes[:, 6]):
        lignes = np.flatnonzero(pistes[:, 6] == piste)
        if len(lignes) < LONGUEUR_MINIMALE:
            continue
        for segment in np.array_split(lignes, min(VUES_PAR_PISTE, len(lignes))):
            choisies.append(segment[qualite[segment].argmax()])
    return pistes[np.sort(np.array(choisies, dtype=int))]


def _encoder(chemin_video: Path, vues: np.ndarray) -> np.ndarray:
    from reid import ReIDModel  # import tardif : lourd, et inutile quand le cache suffit

    modele = ReIDModel.from_pretrained(ENCODEUR)
    # NumPy ne connaît pas bfloat16 : la sortie du réseau est remise en float32.
    modele._backbone.register_forward_hook(lambda _module, _entree, sortie: sortie.float())
    morceaux = []
    for numero, image in enumerate(video.lire(chemin_video)):
        du_moment = vues[vues[:, 0] == numero]
        if len(du_moment):
            with precision_rapide():
                morceaux.append(modele.extract_embeddings(sv.Detections(xyxy=du_moment[:, 1:5]), image))
    vecteurs = np.concatenate(morceaux)
    return vecteurs / np.linalg.norm(vecteurs, axis=1, keepdims=True)


def _cle(vue: np.ndarray) -> tuple[float, ...]:
    return tuple(vue[:5].tolist())  # image et boîte


def _lire_cache(cache: Path) -> dict[tuple[float, ...], np.ndarray]:
    if not cache.is_file():
        return {}
    with np.load(cache) as contenu:
        if str(contenu["encodeur"]) != ENCODEUR:
            return {}
        return {tuple(vue.tolist()): vecteur for vue, vecteur in zip(contenu["vues"], contenu["vecteurs"])}
