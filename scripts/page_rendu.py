"""Prépare le rendu : les vidéos et les journaux, puis une page qui présente ces vidéos avec leur habillage.

La page est livrables/index.html. Elle a l'interface de la vitrine : bandes de temps, moments, éléments à cocher. Un double-clic
suffit pour l'ouvrir, sans Internet ni serveur. Relancer la commande pour un sport remplace ce sport et garde les autres.

Exemple, après « lancer » : python scripts/page_rendu.py configs/football.yaml configs/basketball.yaml configs/handball.yaml configs/rugby.yaml
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import re
import shutil
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from scripts.exporter_vitrine import exporter  # noqa: E402
from suivi_joueur import config  # noqa: E402
from suivi_joueur.__main__ import LIVRABLES, executer, livrer  # noqa: E402

VITRINE = RACINE / "vitrine"
EN_LIGNE = "https://github.com/cephasbrou7/Computer-Vision/blob/main/vitrine/"
SPORTS = ("football", "basketball", "handball", "rugby")
FICHIERS = ("donnees.json", "isole.mp4", "origine.mp4", "images.webp", "masque.webp")


def preparer(reglages: config.Config) -> None:
    """Copie les deux fichiers à rendre, puis range ce que la page doit lire dans livrables/page/<sport>/."""
    sport = reglages.sortie.name
    if sport not in SPORTS:
        raise ValueError(f"le dossier `sortie` doit porter le nom d'un sport : {', '.join(SPORTS)}")
    livrer(reglages)
    brouillon, dossier = reglages.sortie / "page", LIVRABLES / "page" / sport
    exporter(reglages, brouillon, temoin=False)
    dossier.mkdir(parents=True, exist_ok=True)
    for nom in FICHIERS:
        (dossier / f"{nom}.js").write_text(emballer(f"{sport}/{nom}", (brouillon / nom).read_bytes()), encoding="utf-8")
    shutil.copyfile(brouillon / "vignette.webp", dossier / "vignette.webp")
    fiche = decrire(reglages)
    (dossier / "fiche.json").write_text(json.dumps(fiche, ensure_ascii=False, indent=1), encoding="utf-8")


def emballer(chemin: str, contenu: bytes) -> str:
    """Un navigateur refuse à une page ouverte depuis le disque de lire un fichier, mais pas de charger un script."""
    return f"deballer({json.dumps(chemin)},{json.dumps(base64.b64encode(contenu).decode())});\n"


def decrire(reglages: config.Config) -> dict:
    joueur, clics = reglages.joueur, len(reglages.cible.rappels)
    note = "Le joueur est choisi d'un seul clic. Ensuite, le programme le suit sans aide."
    if clics:
        note = f"Le joueur est choisi d'un clic au départ. Le programme l'a perdu ensuite : {clics} autre{'s' * (clics > 1)} clic{'s' * (clics > 1)} le lui redonne{'nt' * (clics > 1)}."
    return {
        "sport": reglages.sortie.name, "type": ", ".join(filter(None, [f"N° {joueur.numero}" if joueur.numero != "" else "", joueur.equipe])),
        "note": note, "exemple": reglages.video.resolve().is_relative_to(VITRINE.resolve()),
    }


def ecrire_page(dossier: Path) -> list[str]:
    """Écrit index.html à partir de la page de la vitrine, avec les sports déjà préparés."""
    fiches = {sport: json.loads(chemin.read_text(encoding="utf-8")) for sport in SPORTS if (chemin := dossier / "page" / sport / "fiche.json").is_file()}
    if not fiches:
        return []
    page = (VITRINE / "index.html").read_text(encoding="utf-8")
    style = re.sub(r"url\((\S+?\.woff2)\)", lambda police: f"url(data:font/woff2;base64,{base64.b64encode((VITRINE / police[1]).read_bytes()).decode()})",
                   (VITRINE / "vitrine.css").read_text(encoding="utf-8"))
    donnees = json.dumps(fiches, ensure_ascii=False).replace("<", "\\u003c")
    code = f'window.RENDU = {donnees};\nwindow.ADRESSES_MATCHS = ["page/"];\n' + (VITRINE / "vitrine.js").read_text(encoding="utf-8")
    sources = re.search(r"<ul>(.*?)</ul>", page, re.S)[1].strip()
    if not all(fiche["exemple"] for fiche in fiches.values()):
        fournies = " et ".join(sport for sport, fiche in fiches.items() if not fiche["exemple"])
        sources = f"<li>Vidéos fournies pour le projet : {html.escape(fournies)}. À ne pas publier sans l'accord de leur auteur.</li>\n      {sources}"
    if any(fiche["exemple"] for fiche in fiches.values()):
        sources = f"<li><strong>Il reste des vidéos d'exemple dans cette page</strong>, en attendant les vidéos officielles.</li>\n      {sources}"
    else:  # les crédits des exemples ne servent plus
        sources = "\n      ".join(ligne.strip() for ligne in sources.splitlines() if not re.match(r"\s*<li>(Football, handball|Rugby :)", ligne))
    for ancien, nouveau in (
        (r"<title>.*?</title>", "<title>Le joueur isolé dans chaque sport</title>"),
        (r'(?<=<meta name="description" content=").*?(?=">)', "Les vidéos rendues : un joueur suivi et isolé dans chaque sport, avec ses moments et l'habillage au choix."),
        (r'<link rel="stylesheet" href="vitrine.css">', f"<style>\n{style}</style>"),
        (r'<script src="vitrine.js"></script>', f"<script>\n{code}</script>"),
        (r'(?<=<p id="avis" role="status"></p>)', '<p id="fichiers"></p>'),
        (r'\s*<a id="analyser".*?</a>', ""),  # la page du rendu présente des résultats, sans Internet
        (r"<h2>Tous les passages</h2>", "<h2>Les vidéos rendues</h2>"),
        (r"<p>Ces passages ont été calculés.*?</p>", "<p>L'habillage est posé par la page : cocher ou décocher un élément ne change pas la vidéo rendue. "
         "Celle-ci et son journal sont sous la liste des moments.</p>"),
        (r"<ul>.*?</ul>", f"<ul>\n      {sources}\n    </ul>"),
        (r'href="(?=matchs/|OFL-)', f'href="{EN_LIGNE}'),
    ):
        page, trouves = re.subn(ancien, lambda _: nouveau, page, flags=re.S)
        if not trouves and "matchs/" not in ancien:
            raise ValueError(f"vitrine/index.html a changé : {ancien} est introuvable")
    (dossier / "index.html").write_text(page, encoding="utf-8")
    return list(fiches)


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("configurations", type=Path, nargs="+")
    echecs = executer(preparer, analyseur.parse_args().configurations)
    if sports := ecrire_page(LIVRABLES):
        print(f"\nPage : {LIVRABLES / 'index.html'} ({', '.join(sports)})")
    if echecs:
        raise SystemExit("\n".join(f"Erreur, {chemin} : {erreur or type(erreur).__name__}" for chemin, erreur in echecs.items()))


if __name__ == "__main__":
    main()
