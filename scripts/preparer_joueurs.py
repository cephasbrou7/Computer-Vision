"""Prépare les images de joueurs qui servent à entraîner le modèle d'apparence.

    python scripts/preparer_joueurs.py dossier_de_travail

Seules les images utiles sont lues dans les archives distantes : environ 3 Go au lieu de 21.
Chaque source donne un fichier .npz. Une source déjà prête n'est pas refaite.

| Source           | Sport                             | Licence                    |
| ---------------- | --------------------------------- | -------------------------- |
| SportsMOT train  | football, basketball, volleyball  | CC BY-NC 4.0               |
| E-BARD           | basketball                        | CC BY 4.0                  |
| SoccerNet-ReID   | football                          | non précisée par la source |

Aucune image ne doit être publiée. Les matchs de test n'apparaissent dans aucune source :
« comparaison » vient de quatre matchs de SportsMOT val déjà utilisés pour les réglages.
"""

from __future__ import annotations

import argparse
import io
import random
import re
import struct
import sys
import time
import urllib.request
import zipfile
import zlib
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from telecharger_sportsmot import ADRESSE, FichierDistant  # noqa: E402

HUGGING_FACE = "https://huggingface.co/datasets/"
EBARD = HUGGING_FACE + "GabrieleGiudici/E-BARD-JerseyNumberRecognition/resolve/8de7f603eb350fc9f70de5d983e3ad3cbdf8edc7/all.zip"
SOCCERNET = HUGGING_FACE + "SoccerNet/SN-ReID-2023/resolve/ebb7db1265fd9b9ad532d498daab7cb94cda8b95/train.zip"
MATCHS_COMPARAISON = ("v_G-vNjfx1GGc", "v_2QhNRucNC7E", "v_ITo3sCnpw_k", "v_BgwzTUxJaeU")
EXTRAITS_DE_TEST = ("v_ITo3sCnpw_k_c011", "v_BgwzTUxJaeU_c012")  # réservés, bien qu'issus de ces matchs
MARGE = 0.12               # contexte gardé autour du joueur, pour varier le cadrage à l'entraînement
LARGEUR, HAUTEUR = 160, 320
LECTEURS = 24


class Archive:
    """Archive ZIP distante dont on lit les fichiers un par un, en parallèle."""

    def __init__(self, url: str) -> None:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD")) as reponse:
            self.url = reponse.url
        self.zip = zipfile.ZipFile(io.BufferedReader(FichierDistant(self.url), 8 * 1024 * 1024))
        self.fichiers = {info.filename: info for info in self.zip.infolist()}

    def lire(self, nom: str) -> bytes:
        info = self.fichiers[nom]
        fin = info.header_offset + 30 + len(info.filename.encode()) + 1024 + info.compress_size
        requete = urllib.request.Request(self.url, headers={"Range": f"bytes={info.header_offset}-{fin}"})
        for essai in range(6):
            try:
                with urllib.request.urlopen(requete, timeout=30) as reponse:
                    brut = reponse.read()
                nom_, extra = struct.unpack("<HH", brut[26:30])
                contenu = brut[30 + nom_ + extra:][:info.compress_size]
                contenu = contenu if info.compress_type == zipfile.ZIP_STORED else zlib.decompress(contenu, -15)
                if len(contenu) == info.file_size:
                    return contenu
            except (OSError, zlib.error):
                pass
            time.sleep(2 ** essai / 2)
        raise RuntimeError(f"Lecture impossible : {nom}")


def ouvrir_image(contenu: bytes) -> np.ndarray:
    return cv2.imdecode(np.frombuffer(contenu, np.uint8), cv2.IMREAD_COLOR)


def compresser(image: np.ndarray) -> np.ndarray:
    methode = cv2.INTER_AREA if len(image) > HAUTEUR else cv2.INTER_LINEAR
    return cv2.imencode(".jpg", cv2.resize(image, (LARGEUR, HAUTEUR), interpolation=methode), [cv2.IMWRITE_JPEG_QUALITY, 92])[1]


def ecrire(chemin: Path, vignettes: list[tuple]) -> None:
    """Chaque vignette : (jpeg, joueur, groupe, match, instant, part cachée).

    Les noms de joueurs ne sont fiables qu'à l'intérieur d'un groupe : deux extraits d'un même
    match peuvent montrer la même personne sous deux noms.
    """
    images, *colonnes = zip(*vignettes)
    fins = np.cumsum([len(image) for image in images])
    numeros = [np.unique(np.array(colonne, dtype=str), return_inverse=True) for colonne in colonnes[:3]]
    provisoire = chemin.with_suffix(".partiel.npz")
    np.savez(provisoire, octets=np.concatenate(images), fins=fins, joueur=numeros[0][1], groupe=numeros[1][1],
             match=numeros[2][1], noms_groupes=numeros[1][0], instant=np.array(colonnes[3]), cache=np.array(colonnes[4]))
    provisoire.rename(chemin)
    print(f"{chemin.name} : {len(images)} images, {len(numeros[0][0])} joueurs, {len(numeros[2][0])} matchs", flush=True)


def sportsmot(partie: str, pas: int, garder=lambda extrait: True) -> list[tuple]:
    annotations = Archive(f"{ADRESSE}sportsmot-{partie}-annotations.zip")
    images = Archive(f"{ADRESSE}sportsmot-{partie}-frames.zip")
    par_extrait = defaultdict(list)
    for nom in images.fichiers:
        if nom.endswith(".jpg"):
            par_extrait[nom.split("/")[2]].append(nom)
    taches = []
    for extrait, noms in sorted(par_extrait.items()):
        if garder(extrait):
            boites = np.loadtxt(io.BytesIO(annotations.lire(f"sportsmot/{partie}/{extrait}/gt/gt.txt")), delimiter=",")
            for nom in sorted(noms)[::pas]:
                numero = int(Path(nom).stem)
                taches.append((extrait, nom, numero, boites[boites[:, 0] == numero, 1:6]))

    def decouper(tache) -> list[tuple]:
        extrait, nom, numero, presents = tache
        image, sortie = ouvrir_image(images.lire(nom)), []
        for joueur, x, y, largeur, hauteur in presents:
            if hauteur < 20 or largeur < 8:
                continue
            # Le cadre élargi peut dépasser de l'image : le bord est alors prolongé.
            dx, dy = MARGE * largeur, MARGE * hauteur
            cadre = np.round([x - dx, y - dy, x + largeur + dx, y + hauteur + dy]).astype(int)
            haut, gauche = max(0, -cadre[1]), max(0, -cadre[0])
            bas, droite = max(0, cadre[3] - image.shape[0]), max(0, cadre[2] - image.shape[1])
            morceau = image[max(0, cadre[1]):cadre[3], max(0, cadre[0]):cadre[2]]
            if morceau.size == 0:
                continue
            morceau = cv2.copyMakeBorder(morceau, haut, bas, gauche, droite, cv2.BORDER_REPLICATE)
            autres = presents[presents[:, 0] != joueur]
            commun = (np.clip(np.minimum(x + largeur, autres[:, 1] + autres[:, 3]) - np.maximum(x, autres[:, 1]), 0, None)
                      * np.clip(np.minimum(y + hauteur, autres[:, 2] + autres[:, 4]) - np.maximum(y, autres[:, 2]), 0, None))
            cache = float((commun / (largeur * hauteur)).max(initial=0))
            sortie.append((compresser(morceau), f"{extrait}/{int(joueur)}", extrait, extrait.rsplit("_c", 1)[0], numero, cache))
        return sortie

    with ThreadPoolExecutor(LECTEURS) as lecteurs:
        return [vignette for morceaux in lecteurs.map(decouper, taches) for vignette in morceaux]


def entourer(image: np.ndarray) -> np.ndarray:
    """Donne la même marge aux images déjà découpées au ras du joueur."""
    dy, dx = round(MARGE * image.shape[0]), round(MARGE * image.shape[1])
    return cv2.copyMakeBorder(image, dy, dy, dx, dx, cv2.BORDER_REPLICATE)


def ebard(vues: int = 3) -> list[tuple]:
    """Joueurs de NBA revus à plusieurs minutes d'écart : même match, même maillot, même numéro."""
    archive = Archive(EBARD)
    images = defaultdict(list)
    for nom in archive.fichiers:
        if nom.startswith("annotated/") and nom.endswith(".png"):
            images[nom.rsplit("/", 1)[0]].append(nom)
    taches = []
    for ligne in archive.lire("all.txt").decode().splitlines():
        dossier, _, numero = ligne.split()
        if numero != "nan" and dossier in images:
            noms = sorted(images[dossier], key=lambda nom: int(nom.rsplit("_", 1)[1][:-4]))
            match, action = re.match(r"annotated/(.+)_(\d+)-track_\d+$", dossier).groups()
            taches.append((dossier, match, int(action), numero, [noms[i] for i in np.linspace(0, len(noms) - 1, vues).astype(int)]))
    with ThreadPoolExecutor(LECTEURS) as lecteurs:
        lues = list(lecteurs.map(lambda tache: [ouvrir_image(archive.lire(nom)) for nom in tache[4]], taches))

    # Les deux équipes peuvent avoir le même numéro : on les sépare par la couleur du torse,
    # et on écarte les numéros vus dans les deux couleurs.
    equipes = np.zeros(len(taches), dtype=int)
    par_match = defaultdict(list)
    for rang, tache in enumerate(taches):
        par_match[tache[1]].append(rang)
    for rangs in par_match.values():
        couleurs = np.float32([_couleur_du_torse(lues[rang]) for rang in rangs])
        cv2.setRNGSeed(0)
        if len(rangs) >= 2:
            critere = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 100, 0.1)
            equipes[rangs] = cv2.kmeans(couleurs, 2, None, critere, 10, cv2.KMEANS_PP_CENTERS)[1][:, 0]
    couleurs_du_numero = defaultdict(set)
    for tache, equipe in zip(taches, equipes):
        couleurs_du_numero[tache[1], tache[3]].add(int(equipe))
    sortie = []
    for (dossier, match, action, numero, _), vignettes in zip(taches, lues):
        if len(couleurs_du_numero[match, numero]) == 1:
            sortie += [(compresser(entourer(v)), f"{match}/{numero}", match, match, action, 0.0) for v in vignettes]
    return sortie


def _couleur_du_torse(vignettes: list[np.ndarray]) -> np.ndarray:
    torses = []
    for vignette in vignettes:
        hauteur, largeur = vignette.shape[:2]
        torse = vignette[int(0.2 * hauteur):int(0.5 * hauteur) + 1, int(0.3 * largeur):int(0.7 * largeur) + 1]
        torses.append(np.median(cv2.cvtColor(torse, cv2.COLOR_BGR2LAB).reshape(-1, 3), axis=0))
    return np.median(torses, axis=0)


def soccernet(nombre: int) -> list[tuple]:
    """Joueurs vus par plusieurs caméras sur une même action, dans 400 matchs."""
    archive = Archive(SOCCERNET)
    actions = defaultdict(lambda: defaultdict(list))
    for nom, info in archive.fichiers.items():
        if nom.endswith(".png") and info.file_size < 400_000:
            champs = Path(nom).stem.split("-")
            actions[nom.rsplit("/", 1)[0]][champs[2]].append(nom)
    ordre = sorted(actions)
    random.Random(0).shuffle(ordre)
    choisies = []
    for action in ordre:
        joueurs = actions[action]
        if sum(len(noms) >= 2 for noms in joueurs.values()) >= 5:
            choisies += [(nom, joueur, action) for joueur, noms in sorted(joueurs.items()) for nom in noms[:6]]
        if len(choisies) >= nombre:
            break

    def decouper(tache) -> tuple:
        nom, joueur, action = tache
        image = ouvrir_image(archive.lire(nom))
        return compresser(entourer(image)), joueur, action, action.rsplit("/", 1)[0], int(Path(nom).stem.split("-")[3]), 0.0

    with ThreadPoolExecutor(LECTEURS) as lecteurs:
        return list(lecteurs.map(decouper, choisies))


def pour_comparer(extrait: str) -> bool:
    return extrait.rsplit("_c", 1)[0] in MATCHS_COMPARAISON and extrait not in EXTRAITS_DE_TEST


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("dossier", type=Path)
    analyseur.add_argument("--pas", type=int, default=6, help="une image de SportsMOT sur N")
    analyseur.add_argument("--soccernet", type=int, default=30_000, help="nombre d'images de SoccerNet-ReID, 0 pour s'en passer")
    arguments = analyseur.parse_args()
    arguments.dossier.mkdir(parents=True, exist_ok=True)
    sources = {
        "comparaison": lambda: sportsmot("val", 6, pour_comparer),
        "sportsmot": lambda: sportsmot("train", arguments.pas),
        "ebard": ebard,
    }
    if arguments.soccernet:
        sources["soccernet"] = lambda: soccernet(arguments.soccernet)
    for nom, preparer in sources.items():
        chemin = arguments.dossier / f"{nom}.npz"
        if chemin.is_file():
            print(f"{chemin.name} : déjà prêt")
        else:
            debut = time.time()
            ecrire(chemin, preparer())
            print(f"  en {time.time() - debut:.0f} s", flush=True)


if __name__ == "__main__":
    main()
