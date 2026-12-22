"""Télécharge un seul extrait annoté de SportsMOT, sans l'archive complète de 6,5 Go.

Exemple : python scripts/telecharger_sportsmot.py v_G-vNjfx1GGc_c008

SportsMOT est réservé à un usage non commercial et ne doit pas être redistribué :
les fichiers vont dans donnees/, qui est ignoré par Git.
"""

from __future__ import annotations

import argparse
import configparser
import io
import subprocess
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ADRESSE = "https://storage.googleapis.com/com-roboflow-marketing/trackers/datasets/sportsmot-v1/"


class FichierDistant(io.RawIOBase):
    """Fichier HTTP lu par morceaux, pour n'extraire que l'extrait voulu."""

    def __init__(self, url: str) -> None:
        self.url = url
        self.position = 0
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD")) as reponse:
            self.taille = int(reponse.headers["Content-Length"])

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.position

    def seek(self, decalage: int, origine: int = io.SEEK_SET) -> int:
        base = {io.SEEK_SET: 0, io.SEEK_CUR: self.position, io.SEEK_END: self.taille}[origine]
        self.position = base + decalage
        return self.position

    def readinto(self, tampon) -> int:
        if self.position >= self.taille:
            return 0
        fin = min(self.position + len(tampon), self.taille) - 1
        requete = urllib.request.Request(self.url, headers={"Range": f"bytes={self.position}-{fin}"})
        with urllib.request.urlopen(requete) as reponse:
            morceau = reponse.read()
        tampon[: len(morceau)] = morceau
        self.position += len(morceau)
        return len(morceau)


def ouvrir(nom: str) -> zipfile.ZipFile:
    return zipfile.ZipFile(io.BufferedReader(FichierDistant(ADRESSE + nom), 8 * 1024 * 1024))


def telecharger(extrait: str, partie: str, dossier: Path) -> None:
    racine = f"sportsmot/{partie}/{extrait}"
    destination = dossier / extrait
    destination.mkdir(parents=True, exist_ok=True)
    with ouvrir(f"sportsmot-{partie}-annotations.zip") as archive:
        try:
            (destination / "gt.txt").write_bytes(archive.read(f"{racine}/gt/gt.txt"))
        except KeyError:
            disponibles = "\n".join(sorted({n.split("/")[2] for n in archive.namelist()}))
            raise SystemExit(f"Extrait inconnu : {extrait}. Disponibles :\n{disponibles}") from None
    with ouvrir(f"sportsmot-{partie}-frames.zip") as archive, tempfile.TemporaryDirectory() as temporaire:
        reglages = configparser.ConfigParser()
        reglages.read_string(archive.read(f"{racine}/seqinfo.ini").decode())
        ips = reglages["Sequence"]["frameRate"]
        images = sorted(n for n in archive.namelist() if n.startswith(f"{racine}/img1/") and n.endswith(".jpg"))
        for rang, nom in enumerate(images, start=1):
            (Path(temporaire) / f"{rang:06d}.jpg").write_bytes(archive.read(nom))
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-framerate", ips, "-i", f"{temporaire}/%06d.jpg",
             "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", str(destination / "video.mp4")],
            check=True,
        )
    print(f"{len(images)} images à {ips} images/s dans {destination}")


if __name__ == "__main__":
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("extrait")
    analyseur.add_argument("--partie", choices=["train", "val"], default="val")
    analyseur.add_argument("--dossier", type=Path, default=Path("donnees"))
    arguments = analyseur.parse_args()
    telecharger(arguments.extrait, arguments.partie, arguments.dossier)
