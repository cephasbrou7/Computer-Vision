"""Mesure la version actuelle du programme sur le banc de test : des passages réservés, jamais utilisés pour régler.

    python scripts/banc_mesure.py preparer             # télécharge et découpe les passages (banc/passages.yaml)
    python scripts/banc_mesure.py mesurer --nom osnet-actuel
    python scripts/banc_mesure.py comparer osnet-actuel osnet-specialise

On simule un clic sur chaque joueur annoté visible à la première image. Pour chaque joueur :
- « juste » : part des images où il est présent et bien suivi ;
- « ailleurs » : part des images de la vidéo où le programme montre un autre endroit que lui.
La moyenne se fait par passage, puis par sport, puis entre les sports.

Il faut pandas et pyarrow pour « preparer ». Aucune vidéo n'est ajoutée au dépôt.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import numpy as np
import yaml

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from suivi_joueur import __main__ as programme  # noqa: E402
from suivi_joueur import config, evaluation  # noqa: E402

BANC = RACINE / "banc"
HUB = "https://huggingface.co/datasets"
TAILLE = (1280, 720)
PART_VISIBLE = 0.3  # part de la boîte dans l'image pour dire que le joueur est présent
COLONNES = ["passage", "sport", "statut", "joueur", "images", "correctes", "ailleurs", "transferts", "duree", "erreur"]


def passages(choix: list[str] | None = None) -> list[dict]:
    tous = yaml.safe_load((BANC / "passages.yaml").read_text(encoding="utf-8"))
    inconnus = set(choix or ()) - {p["nom"] for p in tous}
    if inconnus:
        raise SystemExit(f"Passage inconnu : {', '.join(sorted(inconnus))}")
    return [p for p in tous if not choix or p["nom"] in choix]


# --- Préparer -------------------------------------------------------------------------------------------------------

def preparer(passage: dict, dossier: Path) -> None:
    destination = dossier / passage["nom"]
    if (destination / "video.mp4").is_file():
        return
    destination.mkdir(parents=True, exist_ok=True)
    {"panorama": _panorama, "sportsmot": _sportsmot, "soccernet": _soccernet, "fichier": _fichier}[passage["type"]](passage, dossier, destination)
    print(f"{passage['nom']} : prêt")


def _telecharger(adresse: str, chemin: Path) -> Path:
    if not chemin.is_file():
        chemin.parent.mkdir(parents=True, exist_ok=True)
        temporaire = chemin.with_suffix(".partiel")
        with _ouvrir(adresse) as reponse, open(temporaire, "wb") as fichier:
            shutil.copyfileobj(reponse, fichier)
        temporaire.rename(chemin)
    return chemin


def _ouvrir(adresse: str | urllib.request.Request, essais: int = 6):
    """Ouvre une adresse. Hugging Face refuse parfois quand on demande trop vite : attendre, puis réessayer."""
    for essai in range(essais):
        try:
            return urllib.request.urlopen(adresse, timeout=60)
        except urllib.error.HTTPError as erreur:
            if erreur.code not in (429, 503) or essai == essais - 1:
                raise
            time.sleep(int(erreur.headers.get("Retry-After") or 5 * 2 ** essai))


def _panorama(passage: dict, dossier: Path, destination: Path) -> None:
    """Simule une caméra qui suit le jeu dans une vidéo de tout le terrain : les joueurs sortent du champ et reviennent."""
    import pandas as pd

    base, sources = f"{HUB}/{passage['source']}/resolve/main", dossier / "sources" / passage["source"].split("/")[-1]
    boites = pd.read_parquet(_telecharger(f"{base}/annotations/boxes.parquet", sources / "boxes.parquet"),
                             filters=[("sequence", "==", passage["sequence"])])
    film = _telecharger(f"{base}/videos/{passage['sequence']}.mp4", sources / f"{passage['sequence']}.mp4")
    debut, nombre, largeur = passage["debut"], passage["images"], passage["largeur"]
    boites = boites[(boites.frame >= debut) & (boites.frame < debut + nombre)]
    capture = cv2.VideoCapture(str(film))
    ips, cadre = capture.get(cv2.CAP_PROP_FPS), (capture.get(cv2.CAP_PROP_FRAME_WIDTH), capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    hauteur = largeur * 9 // 16

    centres = pd.DataFrame({"image": boites.frame, "x": boites.x + boites.w / 2, "y": boites.y + boites.h / 2})
    milieu = centres.groupby("image").median().reindex(range(debut, debut + nombre)).interpolate().bfill().ffill()
    gauche = np.clip(_lisser(milieu.x.to_numpy(), ips) - largeur / 2, 0, cadre[0] - largeur).round().astype(int)
    haut = np.clip(_lisser(milieu.y.to_numpy(), 2 * ips) - hauteur / 2, 0, max(0, cadre[1] - hauteur)).round().astype(int)

    for _ in range(debut):
        capture.grab()
    images = ["-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{TAILLE[0]}x{TAILLE[1]}", "-r", str(ips), "-i", "-"]
    with subprocess.Popen(_commande(images, destination / "video.mp4"), stdin=subprocess.PIPE) as encodeur:
        for x, y in zip(gauche, haut):
            _, image = capture.read()
            encodeur.stdin.write(cv2.resize(image[y:y + hauteur, x:x + largeur], TAILLE, interpolation=cv2.INTER_CUBIC).tobytes())
    capture.release()

    rang, echelle = boites.frame.to_numpy() - debut, TAILLE[0] / largeur
    x1, y1 = (boites.x.to_numpy() - gauche[rang]) * echelle, (boites.y.to_numpy() - haut[rang]) * echelle
    l, h = boites.w.to_numpy() * echelle, boites.h.to_numpy() * echelle
    dans = np.stack([x1.clip(0, TAILLE[0]), y1.clip(0, TAILLE[1]), (x1 + l).clip(0, TAILLE[0]), (y1 + h).clip(0, TAILLE[1])], 1)
    cotes = dans[:, 2:] - dans[:, :2]
    visibles = cotes.prod(axis=1) >= PART_VISIBLE * l * h
    lignes = np.column_stack([rang + 1, boites.track_id.to_numpy(), dans[:, :2], cotes])[visibles]
    np.savetxt(destination / "gt.txt", lignes, fmt="%d,%d,%.1f,%.1f,%.1f,%.1f,1,1,1")


def _lisser(valeurs: np.ndarray, sigma: float) -> np.ndarray:
    rayon = int(4 * sigma)
    noyau = np.exp(-0.5 * (np.arange(-rayon, rayon + 1) / sigma) ** 2)
    return np.convolve(np.pad(valeurs, rayon, mode="edge"), noyau / noyau.sum(), "valid")


def _sportsmot(passage: dict, dossier: Path, destination: Path) -> None:
    """Prend les images dans l'archive « test » de SportsMOT, sans la télécharger en entier (23 Go)."""
    import pandas as pd

    index = _telecharger(f"{HUB}/trackbench/sportsmot/resolve/main/frames/index_test.parquet", dossier / "sources/sportsmot_test.parquet")
    images = pd.read_parquet(index, filters=[("sequence", "==", passage["sequence"])]).sort_values("frame").head(passage["images"])
    with TemporaryDirectory() as temporaire:
        def extraire(element: tuple) -> None:
            rang, (adresse, debut, taille) = element
            requete = urllib.request.Request(adresse, headers={"Range": f"bytes={debut}-{debut + taille - 1}"})
            with _ouvrir(requete) as reponse:
                (Path(temporaire) / f"{rang:06d}.jpg").write_bytes(reponse.read())

        with ThreadPoolExecutor(8) as ouvriers:
            list(ouvriers.map(extraire, enumerate(zip(images.shard, images.offset, images["size"]))))
        _encoder(["-framerate", "25", "-i", f"{temporaire}/%06d.jpg"], destination / "video.mp4")


class _ArchiveDistante(io.RawIOBase):
    """Une archive en ligne, lue morceau par morceau : on n'en télécharge que les images utiles."""

    def __init__(self, adresse: str):
        requete = urllib.request.Request(adresse, headers={"Range": "bytes=0-0"})
        with _ouvrir(requete) as reponse:
            self.adresse = reponse.url  # adresse finale : évite de redemander le chemin à chaque lecture
            self.taille = int(reponse.headers["Content-Range"].split("/")[1])
        self.position = 0

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.position

    def seek(self, decalage: int, depuis: int = io.SEEK_SET) -> int:
        self.position = {io.SEEK_SET: 0, io.SEEK_CUR: self.position, io.SEEK_END: self.taille}[depuis] + decalage
        return self.position

    def readinto(self, tampon) -> int:
        fin = min(self.position + len(tampon), self.taille)
        if self.position >= fin:
            return 0
        with _ouvrir(urllib.request.Request(self.adresse, headers={"Range": f"bytes={self.position}-{fin - 1}"})) as reponse:
            lu = reponse.read()
        tampon[:len(lu)] = lu
        self.position += len(lu)
        return len(lu)


def _soccernet(passage: dict, dossier: Path, destination: Path) -> None:
    """Prend les images et les joueurs annotés d'une séquence de SoccerNet-GSR (archives de 5 à 11 Go)."""
    distante = _ArchiveDistante(f"{HUB}/{passage['source']}/resolve/main/{passage['partie']}.zip")
    with zipfile.ZipFile(io.BufferedReader(distante, 1 << 20)) as archive, TemporaryDirectory() as temporaire:
        noms = sorted(n for n in archive.namelist() if passage["sequence"] in n.split("/"))
        annotations = json.loads(archive.read(next(n for n in noms if n.endswith("Labels-GameState.json"))))
        for rang, nom in enumerate([n for n in noms if n.endswith(".jpg")][:passage["images"]], 1):
            (Path(temporaire) / f"{rang:06d}.jpg").write_bytes(archive.read(nom))
        _encoder(["-framerate", "25", "-i", f"{temporaire}/%06d.jpg", "-vf", "scale=1280:720:flags=area"], destination / "video.mp4")

    images = {i["image_id"]: (int(Path(i["file_name"]).stem), TAILLE[0] / i["width"], TAILLE[1] / i["height"]) for i in annotations["images"]}
    lignes = []
    for a in annotations["annotations"]:
        if a.get("attributes", {}).get("role") in ("player", "goalkeeper") and a.get("bbox_image"):
            (image, kx, ky), boite = images[a["image_id"]], a["bbox_image"]
            if image <= passage["images"]:
                lignes.append((image, a["track_id"], boite["x"] * kx, boite["y"] * ky, boite["w"] * kx, boite["h"] * ky))
    np.savetxt(destination / "gt.txt", sorted(lignes), fmt="%d,%d,%.1f,%.1f,%.1f,%.1f,1,1,1")


def _fichier(passage: dict, dossier: Path, destination: Path) -> None:
    """Une vidéo entière, téléchargée ou déposée à la main dans donnees/banc/sources/."""
    source = dossier / "sources" / passage["fichier"]
    if not source.is_file():
        if "adresse" not in passage:
            raise SystemExit(f"{passage['nom']} : déposez « {passage['fichier']} » dans {source.parent}")
        _telecharger(passage["adresse"], source)
    if source.suffix == ".mp4":  # extrait déjà à la bonne taille : le garder tel quel
        shutil.copyfile(source, destination / "video.mp4")
        return
    debut = passage.get("debut", 0)
    filtre = f"trim=start_frame={debut}:end_frame={debut + passage['images']},setpts=PTS-STARTPTS,scale=1280:720"
    _encoder(["-i", str(source), "-an", "-vf", filtre], destination / "video.mp4")


def _encoder(entree: list[str], sortie: Path) -> None:
    subprocess.run(_commande(entree, sortie), check=True)


def _commande(entree: list[str], sortie: Path) -> list[str]:
    return ["ffmpeg", "-y", "-loglevel", "error", *entree, "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
            "-pix_fmt", "yuv420p", str(sortie)]


# --- Mesurer --------------------------------------------------------------------------------------------------------

def mesurer(passage: dict, dossier: Path, sorties: Path, avec_numeros: bool) -> list[dict]:
    reglages = config.charger(RACINE / "configs" / f"{passage['sport']}.yaml")
    reglages.video, reglages.sortie = dossier / passage["nom"] / "video.mp4", sorties / passage["nom"]
    reglages.numeros.actif = avec_numeros
    reglages.joueur.numero = ""
    a_la_main = BANC / "annotations" / f"{passage['nom']}.txt"
    annotations = evaluation.lire_annotations(a_la_main if a_la_main.is_file() else dossier / passage["nom"] / "gt.txt")
    resultats, duree = programme.resultats(reglages, annotations)
    return [{"passage": passage["nom"], "sport": passage["sport"], "statut": passage["statut"], "joueur": r.joueur,
             "images": r.images, "correctes": r.correctes, "ailleurs": r.ailleurs, "transferts": r.transferts,
             "duree": duree, "erreur": r.erreur} for r in resultats]


def moyennes(lignes: list[dict]) -> tuple[dict[str, tuple], dict[str, tuple]]:
    """(juste, ailleurs) par passage puis par sport."""
    par_passage: dict[str, list] = {}
    sports = {}
    for ligne in lignes:
        juste = int(ligne["correctes"]) / int(ligne["images"])
        par_passage.setdefault(ligne["passage"], []).append((juste, int(ligne["ailleurs"]) / int(ligne["duree"])))
        sports[ligne["passage"]] = ligne["sport"]
    des_passages = {nom: tuple(np.mean(valeurs, axis=0)) for nom, valeurs in par_passage.items()}
    des_sports = {sport: tuple(np.mean([v for nom, v in des_passages.items() if sports[nom] == sport], axis=0))
                  for sport in sorted(set(sports.values()))}
    return des_passages, des_sports


def lire(nom: str) -> list[dict]:
    with open(BANC / "resultats" / f"{nom}.csv", encoding="utf-8") as fichier:
        return list(csv.DictReader(fichier))


def afficher(noms: list[str]) -> None:
    """Tableau Markdown : une ligne par passage, une colonne par version. Entre parenthèses, la part « ailleurs »."""
    mesures = {nom: lire(nom) for nom in noms}
    communs = set.intersection(*({l["passage"] for l in lignes} for lignes in mesures.values()))
    tables = {nom: moyennes([l for l in lignes if l["passage"] in communs]) for nom, lignes in mesures.items()}
    print("| Passage | " + " | ".join(noms) + " |\n|" + " --- |" * (len(noms) + 1))
    for rang in (0, 1):
        for cle in tables[noms[0]][rang]:
            valeurs = [tables[nom][rang][cle] for nom in noms]
            print(f"| {'**' + cle + '**' if rang else cle} | " + " | ".join(f"{j:.1%} ({a:.1%})" for j, a in valeurs) + " |")
    ensemble = [np.mean(list(tables[nom][1].values()), axis=0) for nom in noms]
    print("| **Moyenne des sports** | " + " | ".join(f"{j:.1%} ({a:.1%})" for j, a in ensemble) + " |")


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("--donnees", type=Path, default=RACINE / "donnees/banc")
    commandes = analyseur.add_subparsers(dest="commande", required=True)
    commandes.add_parser("preparer").add_argument("--passages", nargs="+")
    mesure = commandes.add_parser("mesurer")
    mesure.add_argument("--passages", nargs="+")
    mesure.add_argument("--nom", required=True, help="nom du résultat, écrit dans banc/resultats/")
    mesure.add_argument("--sans-numeros", action="store_true")
    mesure.add_argument("--sorties", type=Path, default=RACINE / "sorties/banc")
    commandes.add_parser("comparer").add_argument("noms", nargs="+")
    a = analyseur.parse_args()

    if a.commande == "comparer":
        return afficher(a.noms)
    if a.commande == "preparer":
        for passage in passages(a.passages):
            preparer(passage, a.donnees)
        return None
    chemin = BANC / "resultats" / f"{a.nom}.csv"
    chemin.parent.mkdir(parents=True, exist_ok=True)
    faits = lire(a.nom) if chemin.is_file() else []
    for passage in passages(a.passages):
        print(f"\n=== {passage['nom']} ===", flush=True)
        nouvelles = mesurer(passage, a.donnees, a.sorties, not a.sans_numeros)
        faits = [ligne for ligne in faits if ligne["passage"] != passage["nom"]] + nouvelles
        with open(chemin, "w", newline="", encoding="utf-8") as fichier:
            ecrivain = csv.DictWriter(fichier, COLONNES)
            ecrivain.writeheader()
            ecrivain.writerows(faits)
    afficher([a.nom])
    return None


if __name__ == "__main__":
    main()
