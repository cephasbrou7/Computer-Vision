"""Module 2b : suivi de tous les joueurs, pour relier les détections entre images."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import supervision as sv
from trackers import BoTSORTTracker, ByteTrackTracker
from trackers.reid.config import ReIDConfig

from . import apparence, plans, video
from .config import Suivi
from .geometrie import part_commune

# Une détection qui ressemble à la piste peut lui être associée même si leurs boîtes se recouvrent peu.
RECOUVREMENT = 0.1   # IoU minimum : l'apparence ne fait pas sauter une piste à l'autre bout du terrain
RESSEMBLANCE = 0.6   # cosinus minimum entre la détection et la piste
DIFFERENCE = 0.68    # sous ce cosinus, une détection bien visible n'est pas associée à la piste, même au même endroit
PART_RACCORD = 0.5  # part de la plus petite boîte contenue dans l'autre, entre la fin d'une piste et sa suite


class _Empreintes:
    """Donne à BoT-SORT des empreintes calculées d'avance, au lieu d'un réseau à appeler à chaque image."""

    def __init__(self, detections: np.ndarray, vecteurs: np.ndarray) -> None:
        self._connues = {_cle(ligne[0], ligne[1:5]): vecteur for ligne, vecteur in zip(detections, vecteurs)}
        self.image = 0

    def extract_embeddings(self, detections: sv.Detections, _image: np.ndarray) -> np.ndarray:
        return np.stack([self._connues[_cle(self.image, boite)] for boite in detections.xyxy])


class _BoTSORT(BoTSORTTracker):
    """BoT-SORT dont l'apparence peut aussi interdire une association.

    Dans la version d'origine, elle peut seulement en aider une : quand un joueur en cache un autre,
    la piste du joueur caché continue alors sur celui qui est devant.
    """

    def _association_similarity(self, tracklets, boxes, tracklet_boxes_by_id, scores, embeddings):
        scores_paires = super()._association_similarity(tracklets, boxes, tracklet_boxes_by_id, scores, embeddings)
        if embeddings is None or not tracklets:
            return scores_paires
        # Une empreinte nulle (joueur caché par un autre) ne dit rien.
        connues = [t.feature_bank.feature if t.feature_bank else None for t in tracklets]
        pistes = np.stack([np.zeros(embeddings.shape[1]) if e is None else e for e in connues])
        comparables = pistes.any(axis=1)[:, None] & embeddings.any(axis=1)[None]
        return np.where(comparables & (pistes @ embeddings.T < DIFFERENCE), 0.0, scores_paires)


def suivre(
    chemin_video: Path, detections: np.ndarray, reglages: Suivi, cache: Path | None = None, confirmees: list[int] = (),
) -> np.ndarray:
    """Renvoie un tableau (n, 7) : image, x1, y1, x2, y2, confiance, numéro de piste.

    `cache` garde l'empreinte de chaque détection quand `reglages.apparence` est actif.
    `confirmees` : rangs des détections désignées par l'utilisateur, qui commencent une piste même si elles sont incertaines.
    """
    empreintes = None
    if reglages.apparence:
        if reglages.methode != "botsort" or cache is None:
            raise ValueError("suivi.apparence demande la méthode botsort et un fichier de cache")
        empreintes = _Empreintes(detections, apparence.de_chaque_detection(chemin_video, detections, cache))
    if len(confirmees):
        detections = detections.copy()
        detections[list(confirmees), 5] = reglages.confiance_nouvelle
    ips = video.infos(chemin_video).ips
    coupures = plans.coupures(chemin_video)
    traqueur = _creer(reglages, ips, empreintes)
    lignes = []
    premiere = 0  # numéro de la première piste du plan
    for numero, image in enumerate(video.lire(chemin_video)):
        if numero in coupures:  # nouveau plan : aucune piste ne continue
            traqueur = _creer(reglages, ips, empreintes)
            premiere = 1 + max((int(ligne[6]) for ligne in lignes), default=-1)
        du_moment = detections[detections[:, 0] == numero]
        entree = sv.Detections(
            xyxy=du_moment[:, 1:5],
            confidence=du_moment[:, 5],
            class_id=np.zeros(len(du_moment), dtype=int),
        )
        if empreintes:
            empreintes.image = numero
        # Seul BoT-SORT utilise l'image, pour estimer le mouvement de la caméra.
        suivies = traqueur.update(entree, frame=image if reglages.methode == "botsort" else None)
        for boite, confiance, piste in zip(suivies.xyxy, suivies.confidence, suivies.tracker_id):
            if piste >= 0:  # -1 : piste pas encore confirmée
                lignes.append((numero, *boite, confiance, premiere + piste))
    return np.array(lignes, dtype=np.float64).reshape(-1, 7)


def raccorder(
    pistes: np.ndarray, trou_max: int, separees: set[tuple[int, int]] = frozenset(), coupures: tuple[int, ...] = (),
) -> np.ndarray:
    """Réunit une piste qui s'arrête et une piste qui naît peu après au même endroit.

    Cela arrive quand un joueur est à moitié caché : sa boîte change de taille et le
    suivi lui donne un nouveau numéro. Sa position suffit alors à le reconnaître,
    même s'il est vu de dos après avoir été vu de face. Les paires de `separees` ne sont
    jamais réunies : la couleur du maillot a montré que ce sont deux joueurs.
    Un changement de plan (`coupures`) sépare aussi les pistes : le même endroit de l'image n'est plus le même endroit du terrain.
    """
    if len(pistes) == 0:
        return pistes
    numeros = np.unique(pistes[:, 6])
    premieres = np.array([pistes[np.argmax(pistes[:, 6] == n)] for n in numeros])
    dernieres = np.array([pistes[pistes[:, 6] == n][-1] for n in numeros])
    candidats = []
    for fin in dernieres:
        attente = premieres[:, 0] - fin[0]
        proches = premieres[(attente > 0) & (attente <= trou_max)
                             & (plans.plan(premieres[:, 0], coupures) == plans.plan(fin[0], coupures))]
        for debut, score in zip(proches, part_commune(fin[1:5], proches[:, 1:5])):
            if score >= PART_RACCORD and (fin[6], debut[6]) not in separees:
                candidats.append((-score, fin[6], debut[6]))

    suite_de: dict[float, float] = {}  # nouvelle piste -> piste qu'elle prolonge
    for _, ancienne, nouvelle in sorted(candidats):
        if nouvelle not in suite_de and ancienne not in suite_de.values():
            suite_de[nouvelle] = ancienne
    raccordees = pistes.copy()
    # Une suite commence toujours après la piste qu'elle prolonge : l'ordre du temps suffit.
    for nouvelle in premieres[np.argsort(premieres[:, 0]), 6]:
        if nouvelle in suite_de:
            suite_de[nouvelle] = suite_de.get(suite_de[nouvelle], suite_de[nouvelle])
            raccordees[pistes[:, 6] == nouvelle, 6] = suite_de[nouvelle]
    return raccordees


def _cle(image: float, boite: np.ndarray) -> tuple[float, ...]:
    return (int(image), *map(float, boite))


def _creer(reglages: Suivi, ips: float, empreintes: _Empreintes | None = None):
    communs = {
        "lost_track_buffer": round(reglages.memoire_s * 30),  # la bibliothèque compte à 30 images/s
        "frame_rate": ips,
        "track_activation_threshold": reglages.confiance_nouvelle,
        "high_conf_det_threshold": reglages.confiance_forte,
    }
    if reglages.methode == "botsort":
        if empreintes:
            # La bibliothèque compte en distances : 1 - IoU, et (1 - cosinus) / 2.
            return _BoTSORT(**communs, reid_model=empreintes, reid_config=ReIDConfig(
                proximity_threshold=1 - RECOUVREMENT, appearance_threshold=(1 - RESSEMBLANCE) / 2))
        return BoTSORTTracker(**communs)
    if reglages.methode == "bytetrack":
        return ByteTrackTracker(**communs)
    raise ValueError(f"Méthode de suivi inconnue : {reglages.methode}")
