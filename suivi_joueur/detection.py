"""Module 2a : détection des personnes avec RF-DETR.

Les détections sont enregistrées sur disque. Elles coûtent l'essentiel du calcul,
donc changer de cible ou de réglage de rendu ne les refait pas.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Iterator
from pathlib import Path

import numpy as np

from . import video
from .config import Detection

MODELES = {"nano": "RFDETRNano", "small": "RFDETRSmall", "medium": "RFDETRMedium", "large": "RFDETRLarge"}


def detecter(chemin_video: Path, reglages: Detection, cache: Path) -> np.ndarray:
    """Renvoie un tableau (n, 6) : image, x1, y1, x2, y2, confiance."""
    cle = _cle(chemin_video, reglages)
    if cache.is_file():
        with np.load(cache) as contenu:
            if str(contenu["cle"]) == cle:
                return contenu["detections"]

    modele = _charger_modele(reglages)
    lignes = []
    numero = 0
    for lot in _par_lots(video.lire(chemin_video), reglages.lot):
        # RF-DETR attend du RVB, OpenCV fournit du BVR.
        resultats = modele.predict([image[:, :, ::-1].copy() for image in lot], threshold=reglages.seuil)
        if not isinstance(resultats, list):
            resultats = [resultats]
        for resultat in resultats:
            personnes = resultat[resultat.data["class_name"] == "person"]
            for boite, confiance in zip(personnes.xyxy, personnes.confidence):
                lignes.append((numero, *boite, confiance))
            numero += 1
        # Une ligne entière de temps en temps : « docker compose up » n'affiche rien d'autre.
        print(f"\rDétection : {numero} images", end="\n" if numero % (25 * reglages.lot) == 0 else "", flush=True)
    print()

    detections = np.array(lignes, dtype=np.float32).reshape(-1, 6)
    cache.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(cache, cle=cle, detections=detections)
    return detections


def _charger_modele(reglages: Detection):
    import rfdetr  # import tardif : lourd, et inutile quand le cache suffit

    if reglages.modele not in MODELES:
        raise ValueError(f"Modèle inconnu : {reglages.modele} (choix : {', '.join(MODELES)})")
    options = {"pretrain_weights": reglages.poids} if reglages.poids else {}
    return getattr(rfdetr, MODELES[reglages.modele])(**options)


def _cle(chemin_video: Path, reglages: Detection) -> str:
    etat = Path(chemin_video).stat()
    cle = [str(chemin_video), etat.st_size, etat.st_mtime_ns, reglages.modele, reglages.seuil, reglages.poids]
    if reglages.poids and Path(reglages.poids).is_file():  # d'autres poids sous le même nom changent les détections
        with open(reglages.poids, "rb") as fichier:
            cle.append(hashlib.file_digest(fichier, "sha256").hexdigest())
    if (cadence := video.rythme(chemin_video)).change:  # les numéros d'image dépendent alors de ce choix
        cle += [cadence.ips, cadence.pas]
    return json.dumps(cle)


def _par_lots(elements: Iterable, taille: int) -> Iterator[list]:
    lot = []
    for element in elements:
        lot.append(element)
        if len(lot) == taille:
            yield lot
            lot = []
    if lot:
        yield lot
