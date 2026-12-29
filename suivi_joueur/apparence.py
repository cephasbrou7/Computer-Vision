"""Module 4a : empreintes d'apparence, pour comparer des pistes entre elles.

Un réseau transforme l'image d'un joueur en un vecteur ; deux vues du même joueur
donnent des vecteurs proches. C'est OSNet, ou SOLIDER si `arbitre.apparence` donne ses poids. Quelques vues bien choisies par piste suffisent,
ce qui garde un temps de calcul raisonnable.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import cv2
import numpy as np
import supervision as sv

from . import video
from .calcul import precision_rapide
from .geometrie import iou

ENCODEUR = "osnet_x1_0_sportsmot"  # entraîné sur du football, du basketball et du volleyball
VUES_PAR_PISTE = 8
VUE_DEGAGEE = 0.5  # IoU avec un autre joueur au-delà duquel une détection ne donne pas d'empreinte au suivi
LONGUEUR_MINIMALE = 5  # images ; une piste plus courte ne donne pas d'empreinte fiable


def empreintes(chemin_video: Path, pistes: np.ndarray, cache: Path, poids: Path | None = None) -> dict[int, np.ndarray]:
    """Renvoie, pour chaque piste, une matrice (vues, dimension) de vecteurs normés.

    Les vues sont dans l'ordre du temps. `poids` désigne un modèle SOLIDER ; sans lui, c'est OSNet.
    """
    vues = choisir_vues(pistes)
    if not len(vues):  # aucune piste assez longue
        return {}
    encodeur = f"solider_{hashlib.sha256(poids.read_bytes()).hexdigest()[:12]}" if poids else ENCODEUR
    connus = _lire_cache(cache, encodeur)
    # Une vue ne dépend que de l'image et de la boîte : corriger un numéro de piste ne la recalcule pas.
    manquantes = np.array([_cle(vue) not in connus for vue in vues], dtype=bool)
    if manquantes.any():
        for vue, vecteur in zip(vues[manquantes], _encoder(chemin_video, vues[manquantes], poids)):
            connus[_cle(vue)] = vecteur
        cache.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(cache, encodeur=encodeur, vues=np.array(list(connus)), vecteurs=np.stack(list(connus.values())))
    vecteurs = np.stack([connus[_cle(vue)] for vue in vues])
    return {int(piste): vecteurs[vues[:, 6] == piste] for piste in np.unique(vues[:, 6])}


def de_chaque_detection(chemin_video: Path, detections: np.ndarray, cache: Path) -> np.ndarray:
    """Renvoie un vecteur par détection, pour le suivi. Il est nul quand un autre joueur cache la vue.

    Une vue où deux joueurs se superposent montre un peu des deux : s'en servir ferait suivre le mauvais.
    """
    recouvrement = chevauchement(detections)
    cle = hashlib.sha256(f"{ENCODEUR} {VUE_DEGAGEE}".encode() + detections.tobytes()).hexdigest()
    if cache.is_file():
        with np.load(cache) as contenu:
            if str(contenu["cle"]) == cle:
                return contenu["vecteurs"]
    degagees = recouvrement <= VUE_DEGAGEE
    if not degagees.any():
        return np.zeros((len(detections), 1), np.float32)
    trouves = _encoder(chemin_video, detections[degagees], None)
    vecteurs = np.zeros((len(detections), trouves.shape[1]), np.float32)
    vecteurs[degagees] = trouves
    cache.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(cache, cle=cle, vecteurs=vecteurs)
    return vecteurs


def choisir_vues(pistes: np.ndarray) -> np.ndarray:
    """Choisit des vues réparties dans le temps, où le joueur est dégagé et net."""
    qualite = pistes[:, 5] - 2 * chevauchement(pistes)

    choisies = []
    for piste in np.unique(pistes[:, 6]):
        lignes = np.flatnonzero(pistes[:, 6] == piste)
        if len(lignes) < LONGUEUR_MINIMALE:
            continue
        for segment in np.array_split(lignes, min(VUES_PAR_PISTE, len(lignes))):
            choisies.append(segment[qualite[segment].argmax()])
    return pistes[np.sort(np.array(choisies, dtype=int))]


def chevauchement(boites: np.ndarray) -> np.ndarray:
    """Pour chaque ligne (image, boîte…), le plus grand IoU avec une autre boîte de la même image."""
    resultat = np.zeros(len(boites))
    for image in np.unique(boites[:, 0]):
        lignes = np.flatnonzero(boites[:, 0] == image)
        for ligne in lignes:
            autres = lignes[lignes != ligne]
            if len(autres):
                resultat[ligne] = iou(boites[ligne, 1:5], boites[autres, 1:5]).max()
    return resultat


def _encoder(chemin_video: Path, vues: np.ndarray, poids: Path | None) -> np.ndarray:
    encoder = _solider(poids) if poids else _osnet()
    morceaux = []
    for numero, image in enumerate(video.lire(chemin_video)):
        du_moment = vues[vues[:, 0] == numero]
        if len(du_moment):
            with precision_rapide():
                morceaux.append(encoder(image, du_moment[:, 1:5]))
    vecteurs = np.concatenate(morceaux)
    return vecteurs / np.linalg.norm(vecteurs, axis=1, keepdims=True)


def _osnet():
    from reid import ReIDModel  # import tardif : lourd, et inutile quand le cache suffit

    modele = ReIDModel.from_pretrained(ENCODEUR)
    # NumPy ne connaît pas bfloat16 : la sortie du réseau est remise en float32.
    modele._backbone.register_forward_hook(lambda _module, _entree, sortie: sortie.float())
    return lambda image, boites: modele.extract_embeddings(sv.Detections(xyxy=boites), image)


def _solider(poids: Path):
    import torch

    from . import reconnaissance

    appareil = "cuda" if torch.cuda.is_available() else "cpu"
    reseau = reconnaissance.charger(poids).to(appareil)

    def encoder(image: np.ndarray, boites: np.ndarray) -> np.ndarray:
        coins = np.stack([boites[:, :2], boites[:, 2:]], 1).clip(0, (image.shape[1], image.shape[0])).astype(int)
        joueurs = [_decouper(image, x1, y1, max(x2, x1 + 1), max(y2, y1 + 1)) for (x1, y1), (x2, y2) in coins]
        with torch.inference_mode():
            return reseau(reconnaissance.preparer(np.stack(joueurs)).to(appareil)).float().cpu().numpy()

    return encoder


def _decouper(image: np.ndarray, x1: int, y1: int, x2: int, y2: int) -> np.ndarray:
    joueur = image[y1:y2, x1:x2]
    methode = cv2.INTER_AREA if y2 - y1 > 256 else cv2.INTER_LINEAR
    return cv2.resize(joueur, (128, 256), interpolation=methode)


def _cle(vue: np.ndarray) -> tuple[float, ...]:
    return tuple(vue[:5].tolist())  # image et boîte


def _lire_cache(cache: Path, encodeur: str) -> dict[tuple[float, ...], np.ndarray]:
    if not cache.is_file():
        return {}
    with np.load(cache) as contenu:
        if str(contenu["encodeur"]) != encodeur:
            return {}
        return {tuple(vue.tolist()): vecteur for vue, vecteur in zip(contenu["vues"], contenu["vecteurs"])}
