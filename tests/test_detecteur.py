"""Préparation des images d'entraînement du détecteur."""

import json
import zipfile

import cv2
import numpy as np

from scripts.entrainer_detecteur import ecrire, lire_rugby, separer


def test_un_export_roboflow_devient_un_jeu_a_une_seule_classe(tmp_path):
    donnees = cv2.imencode(".jpg", np.zeros((1440, 2560, 3), np.uint8))[1].tobytes()
    noms = ["match-12_jpg.rf.1.jpg", "match-40_jpg.rf.2.jpg", "autre-7_jpg.rf.3.jpg"]
    annotations = {
        "images": [{"id": i, "file_name": nom} for i, nom in enumerate(noms)],
        "categories": [{"id": 0, "name": "rugby"}, {"id": 1, "name": "Player"}, {"id": 2, "name": "ball"}],
        "annotations": [{"image_id": i, "category_id": 1, "bbox": [2500, 100, 100, 200]} for i in range(3)]
        + [{"image_id": 0, "category_id": 2, "bbox": [10, 10, 10, 10]}],
    }
    with zipfile.ZipFile(tmp_path / "r.zip", "w") as archive:
        archive.writestr("train/_annotations.coco.json", json.dumps(annotations))
        for nom in noms:
            archive.writestr(f"train/{nom}", donnees)
    exemples = lire_rugby(tmp_path / "r.zip")
    apprentissage, validation = separer(exemples, 0.3)
    assert ([e[0] for e in apprentissage], [e[0] for e in validation]) == (['match', 'match'], ['autre'])  # par vidéo
    ecrire(exemples, tmp_path / "train")
    ecrites = json.loads((tmp_path / "train" / "_annotations.coco.json").read_text())
    assert [c["name"] for c in ecrites["categories"]] == ["person"]
    assert len(ecrites["annotations"]) == 3  # le ballon est écarté
    assert ecrites["images"][0]["width"] == 1280 and ecrites["annotations"][0]["bbox"] == [1250, 50, 30, 100]  # coupée au bord
