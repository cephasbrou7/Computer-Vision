"""Un match ouvert dans la page : sa vidéo, le joueur choisi, les réponses et les résultats.

Tout est dans un dossier, donc on peut fermer la page et reprendre plus tard.
"""

from __future__ import annotations

import csv
import json
import re
import secrets
import subprocess
import tempfile
import threading
import time
from dataclasses import Field, asdict, fields
from pathlib import Path

import cv2
import numpy as np
import yaml

from .. import config
from ..cible import Etat, Position
from ..stats import bandes, calculer, moments
from .questions import Question, Reponse, Suivi, Vue, absences, depuis_dictionnaire, en_dictionnaire, piste_a, poser, rappeler

DUREE_MAXIMALE_S = 60   # au-delà, le calcul serait trop long sur un ordinateur ou un Colab gratuit
IPS_MAXIMUM = 31
HAUTEUR_MAXIMALE = 1080
COUPURE_S = 0.5         # une absence plus courte ne coupe pas un passage
PASSAGE_MINIMUM_S = 1.0
MOMENT_MINIMUM_S = 3.0  # extrait téléchargé
IDENTIFIANT = re.compile(r"[0-9]{8}-[0-9]{6}-[0-9a-f]{4}")


class Match:
    def __init__(self, dossier: Path) -> None:
        self.dossier = dossier
        self._verrou = threading.RLock()
        self._suivi: tuple[int, Suivi] | None = None
        self.etat: dict = json.loads((dossier / "etat.json").read_text(encoding="utf-8"))

    @classmethod
    def creer(cls, racine: Path, nom: str) -> Match:
        dossier = racine / f"{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(2)}"
        dossier.mkdir(parents=True)
        etat = {"id": dossier.name, "nom": nom, "phase": "import", "erreur": "", "reponses": [], "retires": []}
        (dossier / "etat.json").write_text(json.dumps(etat, ensure_ascii=False), encoding="utf-8")
        return cls(dossier)

    def noter(self, **valeurs) -> None:
        """Change l'état et l'enregistre. Le fichier est remplacé d'un coup : il n'est jamais à moitié écrit."""
        with self._verrou:
            self.etat.update(valeurs)
            provisoire = self.dossier / "etat.json.tmp"
            provisoire.write_text(json.dumps(self.etat, ensure_ascii=False, indent=1), encoding="utf-8")
            provisoire.replace(self.dossier / "etat.json")

    # --- Vidéo ---------------------------------------------------------------

    @property
    def source(self) -> Path:
        return self.dossier / "source"

    @property
    def extrait(self) -> Path:
        return self.dossier / "extrait.mp4"

    def analyser_source(self) -> None:
        """Lit la durée et les dimensions de la vidéo déposée."""
        sortie = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
             "stream=width,height,avg_frame_rate,duration:format=duration", "-of", "json", str(self.source)],
            capture_output=True, text=True)
        try:
            brut = json.loads(sortie.stdout)
            flux = brut["streams"][0]
            haut, bas = map(float, flux["avg_frame_rate"].split("/"))
            duree = float(brut["format"].get("duration") or flux["duration"])
            self.noter(source={"duree": duree, "ips": haut / bas}, phase="extrait")
        except (json.JSONDecodeError, KeyError, IndexError, ValueError, ZeroDivisionError) as erreur:
            raise ValueError("Ce fichier n'est pas une vidéo lisible.") from erreur

    def apercu_source(self, temps: float) -> bytes:
        sortie = subprocess.run(
            ["ffmpeg", "-v", "error", "-ss", f"{temps:.2f}", "-i", str(self.source), "-frames:v", "1",
             "-vf", "scale=960:-2", "-f", "mjpeg", "-"], capture_output=True)
        if not sortie.stdout:
            raise ValueError("Cette image est illisible.")
        return sortie.stdout

    def decouper(self, debut: float, duree: float) -> None:
        """Prépare l'extrait : images régulières et format lisible par tous les navigateurs."""
        total = self.etat["source"]["duree"]
        debut = min(max(0.0, debut), max(0.0, total - 1))
        duree = min(max(1.0, duree), DUREE_MAXIMALE_S, total - debut)
        ips = self.etat["source"]["ips"]
        filtres = [f"scale=-2:'2*trunc(min({HAUTEUR_MAXIMALE},ih)/2)'"]
        if ips > IPS_MAXIMUM:
            ips = 30.0
        filtres.append(f"fps={ips:.6f}")
        sortie = subprocess.run(
            # Sans images B, l'image numéro N est toujours au même endroit pour le navigateur et pour OpenCV.
            ["ffmpeg", "-y", "-v", "error", "-ss", f"{debut:.3f}", "-i", str(self.source), "-t", f"{duree:.3f}",
             "-vf", ",".join(filtres), "-an", "-c:v", "libx264", "-crf", "16", "-preset", "veryfast",
             "-bf", "0", "-g", "15", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(self.extrait)],
            capture_output=True, text=True)
        if sortie.returncode:
            raise ValueError("L'extrait n'a pas pu être préparé.")
        capture = cv2.VideoCapture(str(self.extrait))
        images = 0
        while capture.grab():
            images += 1
        extrait = {"debut": debut, "duree": images / ips, "ips": ips, "images": images,
                   "largeur": int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)),
                   "hauteur": int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))}
        capture.release()
        if not images:
            raise ValueError("L'extrait est vide.")
        self._effacer_resultats()
        (self.dossier / "detections.npz").unlink(missing_ok=True)
        self.noter(extrait=extrait, phase="choisir", erreur="", reponses=[], retires=[])

    def image(self, numero: int) -> np.ndarray:
        capture = cv2.VideoCapture(str(self.extrait))
        try:
            capture.set(cv2.CAP_PROP_POS_FRAMES, numero)
            ok, image = capture.read()
        finally:
            capture.release()
        if not ok:
            raise ValueError(f"L'extrait n'a pas d'image {numero}.")
        return image

    def vignette(self, vue: Vue, marge: float = 0.25) -> np.ndarray:
        """Portrait d'un joueur, cadré plus large que sa boîte, au format 5 × 6."""
        image = self.image(vue.image)
        x1, y1, x2, y2 = vue.boite
        hauteur = max((y2 - y1) * (1 + 2 * marge), (x2 - x1) * 1.2 * (1 + marge), 12)
        largeur = hauteur * 5 / 6
        echelle = 300 / hauteur
        coin = ((x1 + x2 - largeur) / 2, (y1 + y2 - hauteur) / 2)
        matrice = np.array([[echelle, 0, -coin[0] * echelle], [0, echelle, -coin[1] * echelle]])
        return cv2.warpAffine(image, matrice, (250, 300), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)

    # --- Demande de suivi ----------------------------------------------------

    def demander_suivi(self, configurations: Path, demande: dict) -> None:
        """Écrit la configuration du programme à partir du sport, du clic et du bandeau."""
        sport = demande.get("sport", "")
        modele = configurations / f"{sport}.yaml"
        if not re.fullmatch(r"[a-z]+", sport) or not modele.is_file():
            raise ValueError("Choisissez un sport.")
        reglages = yaml.safe_load(modele.read_text(encoding="utf-8"))
        permis = {f.name for f in fields(config.Joueur)}
        joueur = {cle: str(valeur).strip()[:60] for cle, valeur in demande.get("joueur", {}).items() if cle in permis}
        joueur.setdefault("coin", reglages.get("joueur", {}).get("coin", "bas_gauche"))
        x, y = map(float, demande["point"])
        image = int(demande["image"])
        if not 0 <= image < self.etat["extrait"]["images"]:
            raise ValueError("Cette image n'existe pas.")
        reglages |= {"video": str(self.extrait), "sortie": str(self.dossier), "joueur": joueur,
                     "cible": {"image": image, "point": [x, y]}}
        reglages["rendu"] = reglages.get("rendu", {}) | {"silhouette": bool(demande.get("contour", True))}
        ancienne = self.dossier / "config.yaml"
        if ancienne.is_file():  # garder l'habillage choisi pour le joueur précédent
            affichage = yaml.safe_load(ancienne.read_text(encoding="utf-8")).get("affichage")
            reglages |= {"affichage": affichage} if affichage else {}
        self._ecrire_configuration(reglages)
        self._effacer_resultats()
        self.noter(sport=sport, joueur=joueur, cible={"image": image, "point": [x, y]}, reponses=[], retires=[],
                   contour=reglages["rendu"]["silhouette"], phase="suivi", erreur="")

    def affichages(self) -> list[dict]:
        """Éléments que l'on peut montrer ou cacher sur la vidéo, tels que le programme les déclare.

        La page n'en connaît aucun à l'avance : un élément ajouté à `config.Affichage` y apparaît tout seul.
        """
        choix = config.charger(self.dossier / "config.yaml")
        return [{"cle": f.name, "texte": f.metadata.get("texte", f.name), "aide": f.metadata.get("aide", ""),
                 "actif": getattr(choix.affichage, f.name)}
                for f in _champs_affichage() if self.etat["sport"] in f.metadata.get("sports", [self.etat["sport"]])]

    def changer_affichages(self, actifs: dict) -> None:
        connus = {f.name for f in _champs_affichage()}
        nouveaux = {cle: bool(valeur) for cle, valeur in actifs.items() if cle in connus}
        if nouveaux:
            reglages = yaml.safe_load((self.dossier / "config.yaml").read_text(encoding="utf-8"))
            self._ecrire_configuration(reglages | {"affichage": (reglages.get("affichage") or {}) | nouveaux})

    def _ecrire_configuration(self, reglages: dict) -> None:
        chemin = self.dossier / "config.yaml"
        chemin.write_text(yaml.safe_dump(reglages, allow_unicode=True, sort_keys=False), encoding="utf-8")
        config.charger(chemin)  # signale tout de suite un réglage refusé

    def _effacer_resultats(self) -> None:
        for nom in ("suivi.npz", "journal.csv", "joueur_isole.mp4", "passages.mp4", "reperes.json"):
            (self.dossier / nom).unlink(missing_ok=True)

    # --- Questions -----------------------------------------------------------

    def suivi(self) -> Suivi:
        """Résultat du suivi, gardé en mémoire : chaque question le relit."""
        chemin = self.dossier / "suivi.npz"
        with self._verrou:
            date = chemin.stat().st_mtime_ns
            if self._suivi is None or self._suivi[0] != date:
                self._suivi = (date, Suivi.lire(chemin))
            return self._suivi[1]

    @property
    def reponses(self) -> list[Reponse]:
        return [Reponse(depuis_dictionnaire(r["question"]),
                        Vue(r["choix"]["image"], tuple(r["choix"]["boite"])) if r["choix"] else None)
                for r in self.etat["reponses"]]

    def questions(self) -> list[Question]:
        return poser(self.suivi(), self.reponses)

    def absences(self) -> list[tuple[int, int]]:
        return absences(self.suivi(), self.reponses)

    def rappeler(self, choix: Vue) -> Question:
        return rappeler(self.suivi(), self.reponses, choix)

    def repondre(self, question: Question, choix: Vue | None) -> None:
        with self._verrou:
            brut = {"question": en_dictionnaire(question), "choix": asdict(choix) if choix else None}
            self.noter(reponses=[*self.etat["reponses"], brut])

    def joueurs_suivis(self, numero: int) -> list[Vue]:
        """Tous les joueurs suivis sur une image : l'utilisateur peut aussi désigner l'un d'eux."""
        pistes = self.suivi().pistes
        return [Vue(numero, tuple(map(float, ligne[1:5]))) for ligne in pistes[pistes[:, 0] == numero]]

    def verifier_choix(self, vue: Vue) -> None:
        if piste_a(self.suivi().pistes, vue) is None:
            raise ValueError("Aucun joueur suivi à cet endroit.")

    # --- Résultats -----------------------------------------------------------

    def journal(self) -> list[dict]:
        with (self.dossier / "journal.csv").open(encoding="utf-8") as fichier:
            return list(csv.DictReader(fichier))

    def bilan(self) -> dict:
        lignes = self.journal()
        ips = self.etat["extrait"]["ips"]
        etats = [ligne["etat"] for ligne in lignes]
        passages = decouper_passages(etats, ips)
        # Mêmes calculs que dans la vidéo, sinon la fiche et le bilan filmé donneraient deux durées différentes.
        stats = calculer([_position(ligne) for ligne in lignes], None, ips)
        reperes = self.dossier / "reperes.json"  # absent si la vidéo date d'une ancienne version : sans les joueurs autour
        reperes = (json.loads(reperes.read_text(encoding="utf-8")) if reperes.is_file()
                   else {"bandes": bandes(stats), "moments": moments(stats)})
        visibles = [ligne for ligne in lignes if ligne["etat"] == Etat.SUIVI.value]
        portrait = max(visibles, key=lambda li: float(li["confiance"]) * (float(li["y2"]) - float(li["y1"])), default=None)
        return {
            **reperes, "passages": passages,
            "visible": stats.visible_s, "duree": stats.total_s, "a_verifier": stats.douteuse_s,
            "portrait": portrait and {"image": int(portrait["image"]),
                                      "boite": [float(portrait[c]) for c in ("x1", "y1", "x2", "y2")]},
        }

    def moment(self, debut: int, fin: int) -> bytes:
        """Un moment de la vidéo isolée. Trop court, il est entouré d'un peu de vidéo."""
        total, ips = self.etat["extrait"]["images"], self.etat["extrait"]["ips"]
        if not 0 <= debut < fin <= total:
            raise ValueError("Ce moment n'existe pas.")
        ajout = max(0, round((MOMENT_MINIMUM_S * ips - (fin - debut)) / 2))
        debut, fin = max(0, debut - ajout), min(total, fin + ajout)
        with tempfile.TemporaryDirectory() as dossier:
            chemin = Path(dossier) / "moment.mp4"
            sortie = subprocess.run(
                ["ffmpeg", "-v", "error", "-i", str(self.dossier / "joueur_isole.mp4"),
                 "-vf", f"trim=start_frame={debut}:end_frame={fin},setpts=PTS-STARTPTS", "-r", f"{ips}", "-an", "-c:v", "libx264",
                 "-crf", "20", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(chemin)], capture_output=True)
            if sortie.returncode:
                raise ValueError("L'extrait n'a pas pu être préparé.")
            return chemin.read_bytes()

    def affiche(self) -> np.ndarray:
        """Image qui représente le match dans la liste : le joueur en lumière, ou à défaut une image de la vidéo."""
        if self.etat["phase"] == "pret":
            chemin, numero = self.dossier / "joueur_isole.mp4", self.bilan()["portrait"]
            numero = numero["image"] if numero else 0
        else:
            chemin, numero = self.extrait if self.extrait.is_file() else self.source, self.etat.get("cible", {}).get("image", 0)
        capture = cv2.VideoCapture(str(chemin))
        capture.set(cv2.CAP_PROP_POS_FRAMES, numero)
        ok, image = capture.read()
        capture.release()
        if not ok:
            raise ValueError("Cette image est illisible.")
        return cv2.resize(image, (640, round(640 * image.shape[0] / image.shape[1])), interpolation=cv2.INTER_AREA)

    def monter_passages(self, retires: list[int]) -> None:
        """Met bout à bout les passages gardés, à partir de la vidéo isolée."""
        gardes = [p for rang, p in enumerate(self.bilan()["passages"]) if rang not in retires]
        if not gardes:
            raise ValueError("Gardez au moins un passage.")
        choix = "+".join(f"between(n,{debut},{fin})" for debut, fin in gardes)
        ips = self.etat["extrait"]["ips"]
        provisoire = self.dossier / "passages.tmp.mp4"
        sortie = subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(self.dossier / "joueur_isole.mp4"),
             "-vf", f"select='{choix}',setpts=N/({ips:.6f}*TB)", "-r", f"{ips:.6f}", "-an", "-c:v", "libx264", "-crf", "20",
             "-preset", "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(provisoire)],
            capture_output=True, text=True)
        if sortie.returncode:
            raise ValueError("Le montage des passages a échoué.")
        provisoire.replace(self.dossier / "passages.mp4")
        self.noter(retires=sorted(set(retires)))


def _champs_affichage() -> list[Field]:
    return [f for f in fields(config.Affichage) if isinstance(f.default, bool)]


def decouper_passages(etats: list[str], ips: float) -> list[tuple[int, int]]:
    """Passages (première image, dernière image) où le joueur est à l'image."""
    presentes = [image for image, etat in enumerate(etats) if etat != Etat.PERDU.value]
    if not presentes:
        return []
    groupes = np.split(presentes, np.flatnonzero(np.diff(presentes) > COUPURE_S * ips + 1) + 1)
    return [(int(g[0]), int(g[-1])) for g in groupes if g[-1] - g[0] + 1 >= PASSAGE_MINIMUM_S * ips]


def _position(ligne: dict) -> Position:
    """Une ligne du journal. Le numéro de piste ne sert pas ici."""
    boite = tuple(float(ligne[c]) for c in ("x1", "y1", "x2", "y2")) if ligne["x1"] else None
    return Position(int(ligne["image"]), Etat(ligne["etat"]), None, boite)
