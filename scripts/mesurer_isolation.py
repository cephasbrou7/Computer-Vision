"""Compare la silhouette du joueur à des contours tracés à la main (photos de COCO, val2017).

COCO n'a pas de vidéos de match. On garde les photos avec un ballon et au moins quatre personnes,
et les personnes entières de la taille d'un joueur dans un match. RF-DETR donne la boîte, SAM 2.1 le contour :
ce sont les étapes de la vidéo rendue, sur une seule image à la fois. Le suivi dans le temps n'est pas mesuré ici.

Exemple : python scripts/mesurer_isolation.py --nombre 200
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import urllib.request
import zipfile
from pathlib import Path

import cv2
import numpy as np

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from suivi_joueur.cible import Etat, Position  # noqa: E402
from suivi_joueur.config import Contour, Detection, Rendu  # noqa: E402
from suivi_joueur.contour import Contoureur  # noqa: E402
from suivi_joueur.detection import _charger_modele  # noqa: E402
from suivi_joueur.geometrie import iou  # noqa: E402
from suivi_joueur.silhouette import _traiter  # noqa: E402

ADRESSE = "https://s3.amazonaws.com/images.cocodataset.org/"
PERSONNE, BALLON = 1, 37
HAUTEURS = 60, 250  # pixels : taille habituelle d'un joueur dans nos vidéos
GRAINE = 20261225


def choisir(annotations: dict, nombre: int) -> list[tuple[dict, dict]]:
    """Tire au sort des personnes qui ressemblent à un joueur vu dans un match."""
    photos = {photo["id"]: photo for photo in annotations["images"]}
    objets: dict[int, list[dict]] = {}
    for objet in annotations["annotations"]:
        objets.setdefault(objet["image_id"], []).append(objet)
    choix = []
    for numero in sorted(objets):
        photo, presents = photos[numero], objets[numero]
        personnes = [o for o in presents if o["category_id"] == PERSONNE and not o["iscrowd"]]
        if len(personnes) < 4 or not any(o["category_id"] == BALLON for o in presents):
            continue
        possibles = [o for o in personnes if HAUTEURS[0] <= o["bbox"][3] <= HAUTEURS[1] and _entiere(o["bbox"], photo)]
        choix += [(photo, objet) for objet in possibles]
    random.Random(GRAINE).shuffle(choix)
    return choix[:nombre]


def _entiere(boite: list[float], photo: dict) -> bool:
    x, y, largeur, hauteur = boite
    return x > 2 and y > 2 and x + largeur < photo["width"] - 2 and y + hauteur < photo["height"] - 2 and hauteur > 1.2 * largeur


def _masque_annote(objet: dict, dimensions: tuple[int, int]) -> np.ndarray:
    masque = np.zeros(dimensions, np.uint8)
    for contour in objet["segmentation"]:
        cv2.fillPoly(masque, [np.round(np.array(contour).reshape(-1, 2)).astype(np.int32)], 1)
    return masque.astype(bool)


def _dans_l_image(silhouette, dimensions: tuple[int, int]) -> np.ndarray:
    decalage = np.array([[1, 0, silhouette.coin[0]], [0, 1, silhouette.coin[1]]], np.float32)
    return cv2.warpAffine(silhouette.masque.astype(np.uint8), decalage, dimensions[::-1]).astype(bool)


def main() -> None:
    parseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parseur.add_argument("--nombre", type=int, default=200)
    parseur.add_argument("--modele", default=Contour().modele, help="modèle SAM 2.1 : tiny, small ou base")
    parseur.add_argument("--planche", type=Path, help="image des douze contours les moins bons, pour les regarder")
    parseur.add_argument("--donnees", type=Path, default=RACINE / "donnees" / "coco")
    options = parseur.parse_args()

    fichier = _telecharger_annotations(options.donnees)
    detecteur, contoureur = _charger_modele(Detection()), Contoureur(options.modele)
    scores, vues, photos, non_vus, sans_contour = [], [], set(), 0, 0
    for photo, objet in choisir(json.loads(fichier.read_text()), options.nombre):
        image = cv2.imread(str(_telecharger(f"val2017/{photo['file_name']}", options.donnees)))
        x, y, largeur, hauteur = objet["bbox"]
        trouvees = detecteur.predict(image[:, :, ::-1].copy(), threshold=0.4)
        boites = trouvees.xyxy[trouvees.data["class_name"] == "person"]
        recouvrements = iou(np.array([x, y, x + largeur, y + hauteur]), boites) if len(boites) else np.zeros(1)
        if recouvrements.max() < 0.5:
            non_vus += 1
            continue
        position = Position(0, Etat.SUIVI, 1, tuple(boites[recouvrements.argmax()]), 1.0)
        (_, silhouette), = _traiter([(image, position)], contoureur)
        if silhouette is None:
            sans_contour += 1
            continue
        vrai, trouve = _masque_annote(objet, image.shape[:2]), _dans_l_image(silhouette, image.shape[:2])
        commun = (vrai & trouve).sum()
        eclaire = _elargi(trouve, hauteur)
        photos.add(photo["id"])
        vues.append((commun / (vrai | trouve).sum(), _vignette(image, vrai, trouve, objet["bbox"])))
        scores.append((commun / (vrai | trouve).sum(), (vrai & eclaire).sum() / vrai.sum(), (vrai & eclaire).sum() / eclaire.sum()))

    recouvrement, garde, juste = np.array(scores).T
    if options.planche:
        _planche(vues, options.planche)
    print(f"{len(scores)} joueurs mesurés sur {len(photos)} photos, {non_vus} non détectés, {sans_contour} sans contour fiable")
    print(f"IoU du contour : moyenne {recouvrement.mean():.1%}, médiane {np.median(recouvrement):.1%}, "
          f"au moins 75 % pour {(recouvrement >= 0.75).mean():.1%} des joueurs, moins de 50 % pour {(recouvrement < 0.5).mean():.1%}")
    print(f"Part du joueur éclairée : {garde.mean():.1%} ; part de la zone éclairée qui est bien le joueur : {juste.mean():.1%}")


def _elargi(masque: np.ndarray, hauteur: float) -> np.ndarray:
    """Zone vraiment éclairée : le rendu élargit le contour de 4 pixels, dans un cadre de 720 pixels de haut."""
    rayon = round(4 / 720 * Rendu().zoom * hauteur)
    disque = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * rayon + 1, 2 * rayon + 1))
    return cv2.dilate(masque.astype(np.uint8), disque).astype(bool)


def _vignette(image: np.ndarray, vrai: np.ndarray, trouve: np.ndarray, boite: list[float]) -> np.ndarray:
    """Contour annoté en vert, contour trouvé en rouge."""
    x, y, largeur, hauteur = (int(v) for v in boite)
    marge = hauteur // 6
    zone = np.s_[max(0, y - marge):y + hauteur + marge, max(0, x - marge):x + largeur + marge]
    vue = cv2.resize(image[zone], None, fx=(e := 300 / image[zone].shape[0]), fy=e, interpolation=cv2.INTER_CUBIC)
    for masque, couleur in ((vrai, (0, 220, 0)), (trouve, (0, 0, 255))):
        grand = cv2.resize(masque[zone].astype(np.uint8), vue.shape[1::-1], interpolation=cv2.INTER_NEAREST)
        cv2.drawContours(vue, cv2.findContours(grand, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], -1, couleur, 1)
    return cv2.copyMakeBorder(vue[:, :300], 0, 0, 0, 300 - min(300, vue.shape[1]), cv2.BORDER_CONSTANT)


def _planche(vues: list[tuple[float, np.ndarray]], sortie: Path) -> None:
    pires = [vue[:300] for _, vue in sorted(vues, key=lambda v: v[0])[:12]]
    cv2.imwrite(str(sortie), np.vstack([np.hstack(pires[i:i + 6]) for i in (0, 6)]))


def _telecharger_annotations(dossier: Path) -> Path:
    fichier = dossier / "annotations" / "instances_val2017.json"
    if not fichier.is_file():
        archive = _telecharger("annotations/annotations_trainval2017.zip", dossier)
        with zipfile.ZipFile(archive) as contenu:
            contenu.extract("annotations/instances_val2017.json", dossier)
    return fichier


def _telecharger(nom: str, dossier: Path) -> Path:
    fichier = dossier / nom
    if not fichier.is_file():
        fichier.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(ADRESSE + nom, fichier)
    return fichier


if __name__ == "__main__":
    main()
