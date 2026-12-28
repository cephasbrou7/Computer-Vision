"""Affine RF-DETR Medium pour mieux séparer les joueurs collés les uns aux autres.

Il n'est pas nécessaire de lancer ce script pour utiliser le programme.

    python scripts/entrainer_detecteur.py dossier_de_travail --rugby rugby.zip --sauvegarde dossier

Données :
- des images de rugby annotées, exportées de Roboflow au format COCO (une archive .zip par `--rugby`) ;
- CrowdHuman (CC BY-NC 4.0) : des foules, où les gens se cachent les uns les autres. On garde la partie visible de chacun,
  comme dans COCO, pour que les réglages du suivi restent valables.

Tout le monde devient « person », arbitres compris : le suivi a besoin de voir chacun. Les images de validation du rugby
choisissent la meilleure version. Elles ne jugent pas le résultat : c'est le rôle des matchs réservés.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import zipfile
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

FOULES = "sshao0516/CrowdHuman"
FOULES_VERSION = "d97203da87e348ea69f7a7633a57c21a956120a6"
FOULES_ARCHIVE = "CrowdHuman_train03.zip"
JOUEURS = {"player", "players", "referee", "person", "human"}  # classes gardées, en minuscules
PERSONNES = 4, 60       # une image de foule doit montrer entre 4 et 60 personnes
HAUTEUR_MINIMALE = 0.03  # d'une personne dans une foule, en part de la hauteur de l'image
PART_VALIDATION = 0.15
COTE_MAXIMAL = 1280
EPOQUES = 10
SAUVEGARDE_TOUTES = 3  # époques
PERSONNE = 1  # rang de « person » dans les poids COCO


def lire_rugby(archive: Path) -> list[tuple[str, bytes, list[list[float]]]]:
    """Renvoie (match ou source, image, boîtes x y l h) pour chaque image d'une archive COCO de Roboflow."""
    exemples = []
    with zipfile.ZipFile(archive) as contenu:
        for nom in contenu.namelist():
            if not nom.endswith("_annotations.coco.json"):
                continue
            dossier = nom.rsplit("/", 1)[0] + "/" if "/" in nom else ""
            annotations = json.loads(contenu.read(nom))
            gardees = {c["id"] for c in annotations["categories"] if c["name"].lower() in JOUEURS}
            boites: dict[int, list] = {image["id"]: [] for image in annotations["images"]}
            for a in annotations["annotations"]:
                if a["category_id"] in gardees:
                    boites[a["image_id"]].append(a["bbox"])
            for image in annotations["images"]:
                if boites[image["id"]]:
                    exemples.append((famille(image["file_name"]), contenu.read(dossier + image["file_name"]), boites[image["id"]]))
    if not exemples:
        raise SystemExit(f"{archive} : aucune image annotée. Exporter le jeu au format COCO.")
    return exemples


def famille(nom: str) -> str:
    """Début commun aux images tirées d'une même vidéo : « youtube-607_jpg.rf.22b6.jpg » donne « youtube ».

    Deux images voisines d'une vidéo se ressemblent trop pour que l'une serve à noter ce que l'autre a appris.
    Une capture d'écran porte une date : celles du même jour restent ensemble.
    """
    debut = nom.split(".rf.")[0]
    if date := re.match(r"(.*?\d{4}-\d{2}-\d{2})", debut):
        return date[1]
    return re.sub(r"[-_]?\d+(_(jpg|png|jpeg))*$", "", debut)


def lire_foules(archive: Path, annotations: Path, nombre: int) -> list[tuple[str, bytes, list[list[float]]]]:
    if nombre == 0:
        return []
    exemples = []
    with zipfile.ZipFile(archive) as contenu:
        images = {Path(n).stem: n for n in contenu.namelist() if n.lower().endswith(".jpg")}
        lignes = [ligne for ligne in annotations.read_text().splitlines() if json.loads(ligne)["ID"] in images]
        random.Random(0).shuffle(lignes)
        for ligne in lignes:
            entree = json.loads(ligne)
            personnes = [b for b in entree["gtboxes"] if b["tag"] == "person"]
            ignorees = [b for b in entree["gtboxes"] if b["tag"] != "person" or b.get("extra", {}).get("ignore")]
            # Une zone « ignorée » montre des gens sans boîte : elle apprendrait au modèle à ne pas les voir.
            if ignorees or not PERSONNES[0] <= len(personnes) <= PERSONNES[1]:
                continue
            donnees = contenu.read(images[entree["ID"]])
            hauteur = cv2.imdecode(np.frombuffer(donnees, np.uint8), cv2.IMREAD_GRAYSCALE).shape[0]
            if min(b["fbox"][3] for b in personnes) < HAUTEUR_MINIMALE * hauteur:
                continue
            exemples.append((entree["ID"], donnees, [b["vbox"] for b in personnes]))
            if len(exemples) == nombre:
                break
    return exemples


def separer(exemples: list, part: float) -> tuple[list, list]:
    """Met de côté des familles entières, de la plus petite à la plus grande, jusqu'à la part demandée."""
    tailles = Counter(source for source, *_ in exemples)
    validation: set[str] = set()
    for source, _ in sorted(tailles.items(), key=lambda t: (t[1], t[0])):
        if sum(tailles[s] for s in validation) >= part * len(exemples) or len(validation) == len(tailles) - 1:
            break
        validation.add(source)
    return [e for e in exemples if e[0] not in validation], [e for e in exemples if e[0] in validation]


def ecrire(exemples: list, dossier: Path) -> None:
    """Écrit les images et leurs boîtes au format COCO attendu par RF-DETR."""
    dossier.mkdir(parents=True, exist_ok=True)
    images, annotations = [], []
    for numero, (_, donnees, boites) in enumerate(exemples):
        image = cv2.imdecode(np.frombuffer(donnees, np.uint8), cv2.IMREAD_COLOR)
        echelle = min(1.0, COTE_MAXIMAL / max(image.shape[:2]))
        if echelle < 1:
            image = cv2.resize(image, None, fx=echelle, fy=echelle, interpolation=cv2.INTER_AREA)
        hauteur, largeur = image.shape[:2]
        nom = f"{numero:05d}.jpg"
        cv2.imwrite(str(dossier / nom), image)
        images.append({"id": numero, "file_name": nom, "width": largeur, "height": hauteur})
        for x, y, l, h in boites:
            x1, y1 = max(0.0, x * echelle), max(0.0, y * echelle)
            x2, y2 = min(largeur, (x + l) * echelle), min(hauteur, (y + h) * echelle)
            if x2 - x1 >= 2 and y2 - y1 >= 2:
                annotations.append({"id": len(annotations), "image_id": numero, "category_id": 0, "iscrowd": 0,
                                    "bbox": [x1, y1, x2 - x1, y2 - y1], "area": (x2 - x1) * (y2 - y1)})
    categories = [{"id": 0, "name": "person", "supercategory": "none"}]
    (dossier / "_annotations.coco.json").write_text(json.dumps(
        {"images": images, "annotations": annotations, "categories": categories}))
    print(f"{dossier.name} : {len(images)} images, {len(annotations)} personnes")


def preparer(dossier: Path, rugby: list[Path], foules: int) -> None:
    from huggingface_hub import hf_hub_download

    exemples = [e for archive in rugby for e in lire_rugby(archive)]
    apprentissage, validation = separer(exemples, PART_VALIDATION)
    en_foule = lire_foules(*(Path(hf_hub_download(FOULES, nom, repo_type="dataset", revision=FOULES_VERSION))
                             for nom in (FOULES_ARCHIVE, "annotation_train.odgt")), foules) if foules else []
    print(f"Rugby : {len(apprentissage)} images d'apprentissage, {len(validation)} de validation. Foules : {len(en_foule)}")
    ecrire(apprentissage + en_foule, dossier / "train")
    ecrire(validation, dossier / "valid")


def poids_de_depart(dossier: Path) -> Path:
    """Poids publics de RF-DETR, où la sortie n° 0 reconnaît déjà les personnes.

    RF-DETR garde les premières sorties du modèle d'origine quand le nombre de classes change. Dans COCO, « person » est
    la n° 1 : sans cet échange, le modèle réapprendrait de zéro ce qu'est une personne.
    """
    import rfdetr
    import torch

    chemin = dossier / "depart.pth"
    if not chemin.is_file():
        origine = torch.load(rfdetr.RFDETRMedium().model_config.pretrain_weights, map_location="cpu", weights_only=False)
        for nom, valeurs in origine["model"].items():
            if "class_embed" in nom:
                valeurs[[0, PERSONNE]] = valeurs[[PERSONNE, 0]]  # la n° 0 ne servait à rien dans COCO
        torch.save({"model": origine["model"], "args": origine["args"]}, chemin)
    return chemin


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("dossier", type=Path)
    analyseur.add_argument("--rugby", type=Path, nargs="+", required=True, help="archives COCO de Roboflow")
    analyseur.add_argument("--foules", type=int, default=2000, help="nombre d'images de CrowdHuman ajoutées")
    analyseur.add_argument("--sauvegarde", type=Path, required=True, help="dossier des poids, pour reprendre après une coupure")
    analyseur.add_argument("--epoques", type=int, default=EPOQUES)
    analyseur.add_argument("--lot", type=int, default=8)
    analyseur.add_argument("--appareil", default="cuda")
    arguments = analyseur.parse_args()

    if not (arguments.dossier / "valid" / "_annotations.coco.json").is_file():
        preparer(arguments.dossier, arguments.rugby, arguments.foules)

    import rfdetr

    points = sorted(arguments.sauvegarde.glob("checkpoint_*.ckpt"), key=lambda p: p.stat().st_mtime)
    rfdetr.RFDETRMedium(pretrain_weights=str(poids_de_depart(arguments.dossier))).train(
        dataset_dir=str(arguments.dossier), output_dir=str(arguments.sauvegarde), epochs=arguments.epoques,
        batch_size=arguments.lot, grad_accum_steps=max(1, 16 // arguments.lot), lr=5e-5, lr_encoder=5e-5, warmup_epochs=0.5,
        checkpoint_interval=SAUVEGARDE_TOUTES, device=arguments.appareil, num_workers=2, run_test=False, tensorboard=False,
        **({"resume": str(points[-1])} if points else {}))
    print(f"Poids à garder : {arguments.sauvegarde / 'checkpoint_best_total.pth'}")


if __name__ == "__main__":
    main()
