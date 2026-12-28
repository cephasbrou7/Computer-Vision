"""Serveur de la page. Il n'utilise que la bibliothèque standard : rien à installer de plus."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import threading
import traceback
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlsplit

import cv2
import numpy as np

from .. import config, detection, moment
from . import exemples
from .matchs import IDENTIFIANT, Match
from .questions import Vue, en_dictionnaire

ICI = Path(__file__).parent
STATIQUES = {
    "": (ICI / "index.html", "text/html; charset=utf-8"),
    "page.css": (ICI / "page.css", "text/css; charset=utf-8"),
    "page.js": (ICI / "page.js", "text/javascript; charset=utf-8"),
    "titre.ttf": (ICI.parent / "polices/BarlowCondensed-SemiBold.ttf", "font/ttf"),
    "figtree.woff2": (ICI.parent / "polices/Figtree.woff2", "font/woff2"),
    "grand-numero.woff2": (ICI.parent / "polices/BigShoulders-Numeros.woff2", "font/woff2"),
    "numero.ttf": (ICI.parent / "polices/Anton-Regular.ttf", "font/ttf"),
}
FICHIERS = {  # nom : (type, nom proposé au téléchargement)
    "extrait.mp4": "video/mp4", "joueur_isole.mp4": "video/mp4", "passages.mp4": "video/mp4", "journal.csv": "text/csv",
}
ETAPES = {"identité": "Comparaison des joueurs", "contacts": "Vérification des contacts", "numéros": "Lecture des numéros"}
AFFICHAGE_MINIMUM = 0.4  # confiance à partir de laquelle un joueur est proposé au clic, sauf si le clic suffit à le suivre
TAILLE_MAXIMALE = 4 * 1024 ** 3


class Atelier:
    """Ce que partagent les requêtes : les matchs ouverts, le détecteur et le calcul en cours."""

    def __init__(self, dossier: Path, configurations: Path) -> None:
        self.dossier, self.configurations = dossier, configurations
        self.exemples = dossier / "exemples_corriges"
        self._matchs: dict[str, Match] = {}
        self._detecteur = None
        self._joueurs: dict[tuple, list] = {}
        self._verrou_detecteur = threading.Lock()
        self._verrou = threading.Lock()
        self._calcul: tuple[str, subprocess.Popen, threading.Thread] | None = None
        self.progression: dict[str, dict] = {}
        dossier.mkdir(parents=True, exist_ok=True)

    def match(self, identifiant: str) -> Match:
        with self._verrou:
            if identifiant not in self._matchs:
                chemin = self.dossier / identifiant
                if not IDENTIFIANT.fullmatch(identifiant) or not (chemin / "etat.json").is_file():
                    raise FileNotFoundError("Ce match n'existe pas.")
                match = Match(chemin)
                if match.etat["phase"] in ("suivi", "rendu"):  # la page a été arrêtée pendant un calcul
                    match.noter(phase="choisir" if match.etat["phase"] == "suivi" else "verifier",
                                erreur="Le calcul a été interrompu. Relancez-le.")
                self._matchs[identifiant] = match
            return self._matchs[identifiant]

    def ajouter(self, match: Match) -> None:
        with self._verrou:
            self._matchs[match.etat["id"]] = match

    def liste(self) -> list[dict]:
        etats = []
        for chemin in sorted(self.dossier.glob("*/etat.json"), reverse=True):
            if IDENTIFIANT.fullmatch(chemin.parent.name):
                etat = self.match(chemin.parent.name).etat
                if etat["phase"] != "import":
                    etats.append({"id": etat["id"], "nom": etat["nom"], "phase": etat["phase"],
                                  "joueur": etat.get("joueur"), "sport": etat.get("sport")})
        return etats

    def oublier(self, match: Match) -> None:
        self.arreter(match)
        with self._verrou:
            self._matchs.pop(match.etat["id"], None)
        shutil.rmtree(match.dossier)

    # --- Joueurs d'une image -------------------------------------------------

    def seuils(self) -> dict[str, float]:
        """Confiance minimale d'un joueur proposé au clic, par sport.

        Avec `suivi.clic_confirme`, le programme suit le joueur cliqué même s'il est à moitié caché :
        la page propose alors toutes les détections. Sinon, il pourrait partir sur un voisin.
        """
        seuils = {}
        for chemin in self.configurations.glob("*.yaml"):
            reglages = config.charger(chemin)
            seuils[chemin.stem] = reglages.detection.seuil if reglages.suivi.clic_confirme else AFFICHAGE_MINIMUM
        return seuils

    def joueurs(self, match: Match, numero: int) -> list[dict]:
        """Détecte les joueurs d'une seule image : on peut cliquer sans attendre l'analyse complète."""
        cle = (match.etat["id"], json.dumps(match.etat["extrait"]), numero)
        with self._verrou_detecteur:
            if cle not in self._joueurs:
                reglages = config.Detection()
                self._detecteur = self._detecteur or detection._charger_modele(reglages)
                image = match.image(numero)
                resultat = self._detecteur.predict(image[:, :, ::-1].copy(), threshold=min(AFFICHAGE_MINIMUM, *self.seuils().values()))
                personnes = resultat[resultat.data["class_name"] == "person"]
                # Une détection incertaine est souvent un double du même joueur : elle ne doit pas passer pour un voisin.
                surs = personnes.xyxy[personnes.confidence >= AFFICHAGE_MINIMUM]
                cadre = image.shape[1], image.shape[0]
                self._joueurs[cle] = [
                    {"image": numero, "boite": [float(v) for v in boite], "confiance": float(confiance),
                     "degage": bool(confiance >= AFFICHAGE_MINIMUM and moment.degages(surs, cadre)[(surs == boite).all(axis=1)].all())}
                    for boite, confiance in zip(personnes.xyxy, personnes.confidence)]
            return self._joueurs[cle]

    # --- Calculs longs -------------------------------------------------------

    def lancer(self, commande: str, match: Match) -> None:
        """Un seul calcul à la fois : deux modèles en même temps se gêneraient."""
        with self._verrou:
            if self._calcul and self._calcul[1].poll() is None:
                raise ValueError("Un autre calcul est en cours. Attendez sa fin ou arrêtez-le.")
            processus = subprocess.Popen(
                [sys.executable, "-u", "-m", "suivi_joueur.page.travail", commande, str(match.dossier)],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
            self.progression[match.etat["id"]] = {"texte": "Préparation", "part": 0}
            match.noter(phase="suivi" if commande == "suivre" else "rendu", erreur="")
            surveillant = threading.Thread(target=self._surveiller, args=(commande, match, processus), daemon=True)
            surveillant.start()
            self._calcul = (match.etat["id"], processus, surveillant)

    def arreter(self, match: Match) -> None:
        if self._calcul and self._calcul[0] == match.etat["id"] and self._calcul[1].poll() is None:
            self._calcul[1].terminate()
            self._calcul[2].join()  # il note l'arrêt dans le dossier du match

    def _surveiller(self, commande: str, match: Match, processus: subprocess.Popen) -> None:
        lignes: list[str] = []
        with (match.dossier / f"{commande}.log").open("w", encoding="utf-8") as trace:
            for ligne in processus.stdout:  # les retours chariot des barres de progression coupent aussi les lignes
                trace.write(ligne)
                trace.flush()
                lignes = [*lignes[-20:], ligne.strip()]
                self._avancer(match, ligne)
        code = processus.wait()
        retour = "choisir" if commande == "suivre" else "verifier"
        if code < 0:
            match.noter(phase=retour, erreur="Calcul arrêté.")
        elif code:
            connue = next((li.removeprefix("Erreur : ") for li in reversed(lignes) if li.startswith("Erreur : ")), None)
            match.noter(phase=retour, erreur=connue or "Le calcul a échoué. "
                        f"Le détail est dans {match.dossier / (commande + '.log')}.")
        elif commande == "suivre":
            match.noter(phase="verifier")
        else:
            try:
                match.monter_passages([])
                match.noter(phase="pret")
            except ValueError as erreur:
                match.noter(phase="pret", erreur=str(erreur))

    def _avancer(self, match: Match, ligne: str) -> None:
        total = match.etat["extrait"]["images"]
        compte = re.search(r"(Détection|Rendu) : (\d+) images", ligne)
        contacts = re.match(r"Contour : (\d+) épisodes", ligne)
        etape = re.match(r"Étape : (\w+)", ligne)
        if compte and compte[1] == "Détection":
            etat = {"texte": "Repérage des joueurs", "part": 0.6 * int(compte[2]) / total}
        elif compte:
            etat = {"texte": "Création de la vidéo", "part": int(compte[2]) / total}
        elif ligne.startswith("Détection : "):
            etat = {"texte": "Suivi de tous les joueurs", "part": 0.62}
        elif contacts:
            # Leur nombre n'est pas connu d'avance : montrer au moins que le calcul avance.
            nombre = int(contacts[1])
            etat = {"texte": f"Vérification des contacts : {nombre} fait{'s' if nombre > 1 else ''}",
                    "part": min(0.98, 0.8 + 0.01 * nombre)}
        elif etape:
            etat = {"texte": ETAPES[etape[1]], "part": {"identité": 0.72, "contacts": 0.8, "numéros": 0.98}[etape[1]]}
        else:
            return
        self.progression[match.etat["id"]] = etat


class Requete(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    atelier: Atelier
    noms_acceptes: set[str] | None = None  # None : tous, car Colab donne à la page une adresse imprévisible

    def do_GET(self) -> None:
        self._traiter(self._lire)

    def do_POST(self) -> None:
        self._traiter(self._ecrire)

    def log_message(self, *_) -> None:
        """Pas de ligne par requête : le terminal reste lisible."""

    def _traiter(self, action) -> None:
        try:
            # Un autre site ouvert dans le navigateur ne doit pas pouvoir commander la page.
            hote = (self.headers.get("Host") or "").rsplit(":", 1)[0]
            if self.noms_acceptes is not None and hote not in self.noms_acceptes:
                return self._json({"erreur": "Adresse refusée."}, HTTPStatus.FORBIDDEN)
            if self.command == "POST" and self.headers.get("X-Page") != "1":
                return self._json({"erreur": "Demande refusée."}, HTTPStatus.FORBIDDEN)
            morceaux = urlsplit(self.path)
            action([unquote(m) for m in morceaux.path.strip("/").split("/")],
                   {cle: valeurs[0] for cle, valeurs in parse_qs(morceaux.query).items()})
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True  # le navigateur a changé de page
        except FileNotFoundError as erreur:
            self._json({"erreur": str(erreur)}, HTTPStatus.NOT_FOUND)
        except (ValueError, KeyError, TypeError) as erreur:
            message = str(erreur) if isinstance(erreur, ValueError) else "Demande incomplète."
            self._json({"erreur": message}, HTTPStatus.BAD_REQUEST)
        except Exception:
            traceback.print_exc()
            self._json({"erreur": "Erreur inattendue. Le détail est dans le terminal."}, HTTPStatus.INTERNAL_SERVER_ERROR)

    # --- Lecture -------------------------------------------------------------

    def _lire(self, chemin: list[str], options: dict[str, str]) -> None:
        if len(chemin) == 1 and chemin[0] in STATIQUES:
            fichier, genre = STATIQUES[chemin[0]]
            return self._envoyer(fichier.read_bytes(), genre)
        if chemin == ["api", "matchs"]:
            return self._json({"matchs": self.atelier.liste()})
        if len(chemin) < 3 or chemin[:2] != ["api", "matchs"]:
            raise FileNotFoundError("Page introuvable.")
        match, suite = self.atelier.match(chemin[2]), chemin[3:]
        match suite:
            case []:
                self._json(self._etat(match))
            case ["source.jpg"]:
                self._envoyer(match.apercu_source(float(options.get("t", 0))), "image/jpeg")
            case ["image.jpg"]:
                self._image(match.image(int(options["n"])))
            case ["vignette.jpg"]:
                boite = tuple(float(v) for v in options["b"].split(","))
                if len(boite) != 4 or not np.isfinite(boite).all():
                    raise ValueError("Boîte illisible.")
                self._image(match.vignette(Vue(int(options["n"]), boite)))
            case ["affiche.jpg"]:
                self._image(match.affiche())
            case ["moment.mp4"]:
                debut = int(options["debut"])
                self._envoyer(match.moment(debut, int(options["fin"])), "video/mp4",
                              nom=self._nom(match, f"moment-{int(debut / match.etat['extrait']['ips'])}s.mp4"))
            case ["joueurs"]:
                numero = int(options["n"])
                if options.get("suivis"):
                    self._json({"joueurs": [asdict(v) for v in match.joueurs_suivis(numero)]})
                else:
                    self._json({"joueurs": self.atelier.joueurs(match, numero), "seuils": self.atelier.seuils(), "sur": AFFICHAGE_MINIMUM})
            case [nom] if nom in FICHIERS:
                self._fichier(match.dossier / nom, FICHIERS[nom], match, "telecharger" in options)
            case _:
                raise FileNotFoundError("Page introuvable.")

    def _etat(self, match: Match) -> dict:
        etat = {k: v for k, v in match.etat.items() if k != "reponses"}
        etat["nb_reponses"] = len(match.etat["reponses"])
        if etat["phase"] in ("suivi", "rendu"):
            etat["progression"] = self.atelier.progression.get(etat["id"], {"texte": "Préparation", "part": 0})
        if etat["phase"] in ("verifier", "pret"):
            etat["affichages"] = match.affichages()
            etat["questions"] = [en_dictionnaire(q) for q in match.questions()]
            etat["absences"] = match.absences()
        if etat["phase"] == "pret":
            etat["bilan"] = match.bilan()
        return etat

    # --- Écriture ------------------------------------------------------------

    def _ecrire(self, chemin: list[str], options: dict[str, str]) -> None:
        if chemin == ["api", "matchs"]:
            return self._recevoir_video(options.get("nom", "video"))
        if len(chemin) != 4 or chemin[:2] != ["api", "matchs"]:
            raise FileNotFoundError("Page introuvable.")
        demande = json.loads(self._corps() or b"{}")
        match, action = self.atelier.match(chemin[2]), chemin[3]
        if action == "supprimer":
            self.atelier.oublier(match)
            return self._json({})
        if action == "arreter":
            self.atelier.arreter(match)
        elif match.etat["phase"] in ("suivi", "rendu"):
            raise ValueError("Un calcul est en cours sur ce match.")
        elif action == "extrait":
            match.decouper(float(demande["debut"]), float(demande["duree"]))
        elif action == "suivre":
            match.demander_suivi(self.atelier.configurations, demande)
            self._lancer("suivre", match, "choisir")
        elif action == "repondre":
            self._repondre(match, demande)
        elif action == "annuler":
            if match.etat["reponses"]:
                exemples.retirer(self.atelier.exemples, match, len(match.etat["reponses"]))
                match.noter(reponses=match.etat["reponses"][:-1], phase="verifier")
        elif action == "rendre":
            match.changer_affichages(demande.get("affichage", {}))
            self._lancer("rendre", match, "verifier")
        elif action == "passages":
            match.monter_passages([int(r) for r in demande["retires"]])
        else:
            raise FileNotFoundError("Action inconnue.")
        self._json(self._etat(match))

    def _lancer(self, commande: str, match: Match, retour: str) -> None:
        try:
            self.atelier.lancer(commande, match)
        except ValueError:
            match.noter(phase=retour)
            raise

    def _repondre(self, match: Match, demande: dict) -> None:
        choix = demande["choix"]
        vue = Vue(int(choix["image"]), tuple(map(float, choix["boite"]))) if choix else None
        if demande["genre"] == "rappel":
            if vue is None:
                raise ValueError("Cliquez sur le joueur.")
            question = match.rappeler(vue)
        else:
            question = next((q for q in match.questions() if (q.genre, q.debut, q.fin)
                             == (demande["genre"], demande["debut"], demande["fin"])), None)
            if question is None:
                raise ValueError("Cette question n'est plus ouverte.")
            if vue:
                match.verifier_choix(vue)
        match.repondre(question, vue)
        match.noter(phase="verifier")  # la vidéo déjà faite ne correspond plus aux réponses
        exemples.enregistrer(self.atelier.exemples, match, question, vue)

    def _recevoir_video(self, nom: str) -> None:
        taille = int(self.headers.get("Content-Length") or 0)
        if not 0 < taille <= TAILLE_MAXIMALE:
            self.close_connection = True
            raise ValueError("Le fichier est vide ou dépasse 4 Go.")
        match = Match.creer(self.atelier.dossier, Path(nom).name[:120])
        try:
            with match.source.open("wb") as fichier:
                reste = taille
                while reste:
                    morceau = self.rfile.read(min(reste, 1024 * 1024))
                    if not morceau:
                        raise ConnectionResetError
                    fichier.write(morceau)
                    reste -= len(morceau)
            match.analyser_source()
        except (ValueError, OSError):
            shutil.rmtree(match.dossier)
            raise
        self.atelier.ajouter(match)
        self._json(self._etat(match))

    def _corps(self) -> bytes:
        taille = int(self.headers.get("Content-Length") or 0)
        if taille > 1024 * 1024:
            self.close_connection = True
            raise ValueError("Demande trop longue.")
        return self.rfile.read(taille)

    # --- Envoi ---------------------------------------------------------------

    def _json(self, contenu: dict, code: HTTPStatus = HTTPStatus.OK) -> None:
        if code != HTTPStatus.OK:
            self.close_connection = True  # le corps de la demande n'a peut-être pas été lu
        self._envoyer(json.dumps(contenu, ensure_ascii=False).encode(), "application/json; charset=utf-8", code)

    @staticmethod
    def _nom(match: Match, fichier: str) -> str:
        """Nom proposé au téléchargement, avec celui du joueur."""
        joueur = re.sub(r"[^\w-]+", "_", match.etat.get("joueur", {}).get("nom", "")).strip("_")
        return f"{joueur}_{fichier}" if joueur else fichier

    def _image(self, image: np.ndarray) -> None:
        self._envoyer(cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tobytes(), "image/jpeg")

    def _envoyer(self, contenu: bytes, genre: str, code: HTTPStatus = HTTPStatus.OK, nom: str = "") -> None:
        self.send_response(code)
        if nom:
            self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{quote(nom)}")
        self.send_header("Content-Type", genre)
        self.send_header("Content-Length", str(len(contenu)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(contenu)

    def _fichier(self, chemin: Path, genre: str, match: Match, telecharger: bool) -> None:
        """Envoie un fichier, ou la partie demandée : sans cela, on ne peut pas avancer dans une vidéo."""
        if not chemin.is_file():
            raise FileNotFoundError("Ce fichier n'est pas encore prêt.")
        taille = chemin.stat().st_size
        debut, fin = 0, taille - 1
        plage = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
        if plage and (plage[1] or plage[2]):
            if plage[1]:
                debut, fin = int(plage[1]), min(int(plage[2] or fin), fin)
            else:
                debut = max(0, taille - int(plage[2]))
            if debut > fin:
                self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                self.send_header("Content-Range", f"bytes */{taille}")
                self.send_header("Content-Length", "0")
                return self.end_headers()
        self.send_response(HTTPStatus.PARTIAL_CONTENT if plage else HTTPStatus.OK)
        self.send_header("Content-Type", genre)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(fin - debut + 1))
        self.send_header("Cache-Control", "no-store")
        if plage:
            self.send_header("Content-Range", f"bytes {debut}-{fin}/{taille}")
        if telecharger:
            self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{quote(self._nom(match, chemin.name))}")
        self.end_headers()
        with chemin.open("rb") as fichier:
            fichier.seek(debut)
            reste = fin - debut + 1
            while reste:
                morceau = fichier.read(min(reste, 256 * 1024))
                if not morceau:
                    break
                self.wfile.write(morceau)
                reste -= len(morceau)


def creer(atelier: Atelier, adresse: str, port: int, tous_les_noms: bool = False) -> ThreadingHTTPServer:
    requete = type("RequeteAtelier", (Requete,), {
        "atelier": atelier, "noms_acceptes": None if tous_les_noms else {"127.0.0.1", "localhost"}})
    serveur = ThreadingHTTPServer((adresse, port), requete)
    serveur.daemon_threads = True
    return serveur
