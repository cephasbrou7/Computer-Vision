"""Spécialise SOLIDER sur des joueurs, puis le compare au modèle d'apparence actuel (OSNet).

    python scripts/preparer_joueurs.py dossier_de_travail
    python scripts/entrainer_apparence.py dossier_de_travail --sauvegarde dossier_durable

L'entraînement s'enregistre régulièrement. Relancer la même commande le reprend où il s'est
arrêté. Le score utilise des matchs absents de l'entraînement, mais sert à choisir le modèle :
la preuve finale vient des matchs réservés au test, pas de ce script.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")  # avant torch : moins de mémoire perdue

import cv2
import numpy as np
import torch
from torch.nn import functional as F

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from suivi_joueur.reconnaissance import HAUTEUR, LARGEUR, Reseau, poids_de_depart, preparer  # noqa: E402

SOLIDER = "tuandunghcmut/solider_{}_224"  # copie des poids officiels au format safetensors
SOLIDER_VERSIONS = {"tiny": "1749a75271a2cb392909fb3a3729202c7207d5d0", "small": "97f555fb6fbd60407ef62da909077f7d994e39cb",
                    "base": "2e19bedd2bd8a0dbe90ce3f8e655e51c3f246c88"}
JOUEURS, VUES = 8, 4       # par groupe : 8 joueurs du même extrait, 4 images chacun
PARTS = {"sportsmot": 0.55, "ebard": 0.15, "soccernet": 0.30}
TEMPERATURE = 0.07
CACHE_MAXIMUM = 0.6        # au-delà, un autre joueur couvre presque tout le cadre
MARGE = 0.12               # la même que dans preparer_joueurs.py
FENETRE = 75               # images : 3 secondes
ECART = 2                  # fenêtres entre la question et la réponse


class Vignettes:
    def __init__(self, chemin: Path) -> None:
        with np.load(chemin) as contenu:
            self.octets, self.fins = contenu["octets"], contenu["fins"]
            self.joueur, self.groupe, self.match = contenu["joueur"], contenu["groupe"], contenu["match"]
            self.instant, self.cache, self.noms_groupes = contenu["instant"], contenu["cache"], contenu["noms_groupes"]
        self.par_groupe = defaultdict(lambda: defaultdict(list))
        for rang in np.flatnonzero(self.cache < CACHE_MAXIMUM):
            self.par_groupe[int(self.groupe[rang])][int(self.joueur[rang])].append(int(rang))
        self.groupes = [g for g, joueurs in self.par_groupe.items()
                        if len(joueurs) >= 4 and sum(len(v) >= 2 for v in joueurs.values()) >= 2]

    def image(self, rang: int) -> np.ndarray:
        debut = self.fins[rang - 1] if rang else 0
        return cv2.imdecode(self.octets[debut:self.fins[rang]], cv2.IMREAD_COLOR)


def au_ras(image: np.ndarray) -> np.ndarray:
    """Retire la marge : le joueur tel que le programme le découpe."""
    hauteur, largeur = image.shape[:2]
    dy, dx = (round(cote * MARGE / (1 + 2 * MARGE)) for cote in (hauteur, largeur))
    return cv2.resize(image[dy:hauteur - dy, dx:largeur - dx], (LARGEUR, HAUTEUR), interpolation=cv2.INTER_AREA)


def deformer(image: np.ndarray, hasard: random.Random) -> np.ndarray:
    """Cadrage imprécis, joueur lointain, flou et lumière variables, comme dans un match filmé."""
    hauteur, largeur = image.shape[:2]
    bords = [MARGE / (1 + 2 * MARGE) + hasard.uniform(-0.07, 0.07) for _ in range(4)]
    haut, bas = int(max(0, bords[0]) * hauteur), int(hauteur - max(0, bords[1]) * hauteur)
    gauche, droite = int(max(0, bords[2]) * largeur), int(largeur - max(0, bords[3]) * largeur)
    image = image[haut:bas, gauche:droite]
    if hasard.random() < 0.15:  # le bas du corps est souvent caché ou hors du champ
        image = image[:int(len(image) * hasard.uniform(0.55, 0.9))]
    if hasard.random() < 0.4:
        petite = hasard.randint(40, 120)
        image = cv2.resize(image, (petite // 2, petite), interpolation=cv2.INTER_AREA)
    image = cv2.resize(image, (LARGEUR, HAUTEUR), interpolation=cv2.INTER_LINEAR)
    if hasard.random() < 0.5:
        image = image[:, ::-1]
    if hasard.random() < 0.5:  # léger : la couleur du maillot reste l'indice principal
        image = np.clip(image * hasard.uniform(0.8, 1.2) + hasard.uniform(-15, 15), 0, 255).astype(np.uint8)
    if hasard.random() < 0.3:
        h, l = hasard.randint(30, 90), hasard.randint(20, 60)
        y, x = hasard.randint(0, HAUTEUR - h), hasard.randint(0, LARGEUR - l)
        image = image.copy()
        image[y:y + h, x:x + l] = [hasard.randint(0, 255) for _ in range(3)]
    return image


def composer(sources: dict[str, Vignettes], groupes: int, pas: int, lecteurs: ThreadPoolExecutor):
    """Lot d'images du pas donné. Il ne dépend que du numéro du pas : une reprise continue à l'identique."""
    hasard = random.Random(pas)
    noms = list(sources)
    choisies = []
    for _ in range(groupes):
        nom = hasard.choices(noms, [PARTS[n] for n in noms])[0]
        source = sources[nom]
        groupe = hasard.choice(source.groupes)
        joueurs = source.par_groupe[groupe]
        revus = [j for j, vues in joueurs.items() if len(vues) >= 2]
        seuls = [j for j, vues in joueurs.items() if len(vues) < 2]  # utiles comme adversaires à écarter
        presents = hasard.sample(revus, min(JOUEURS, len(revus)))
        presents += hasard.sample(seuls, min(JOUEURS - len(presents), len(seuls)))
        for joueur in presents:
            vues = joueurs[joueur]
            for rang in hasard.sample(vues, min(VUES, len(vues))):
                choisies.append((source, rang, (nom, joueur), (nom, groupe), (nom, int(source.match[rang])), hasard.random()))
    images = list(lecteurs.map(lambda c: deformer(c[0].image(c[1]), random.Random(c[5])), choisies))
    etiquettes = [torch.tensor(np.unique([f"{a}/{b}" for a, b in colonne], return_inverse=True)[1])
                  for colonne in list(zip(*choisies))[2:5]]
    return preparer(np.stack(images)), etiquettes


def perte(vecteurs: torch.Tensor, joueur: torch.Tensor, groupe: torch.Tensor, match: torch.Tensor) -> torch.Tensor:
    """Rapproche les images d'un même joueur et éloigne les autres, surtout ceux du même extrait."""
    meme = joueur[:, None] == joueur[None]
    # Même match mais autre extrait : c'est peut-être la même personne sous un autre nom, donc on ignore.
    ignorer = (match[:, None] == match[None]) & (groupe[:, None] != groupe[None])
    soi = torch.eye(len(joueur), dtype=torch.bool, device=joueur.device)
    log = (vecteurs @ vecteurs.T / TEMPERATURE).masked_fill(soi | ignorer, float("-inf")).log_softmax(1)
    positifs = meme & ~soi
    utiles = positifs.any(1)
    return -(log.masked_fill(~positifs, 0).sum(1)[utiles] / positifs.sum(1)[utiles]).mean()


# --- Comparaison ---------------------------------------------------------------------------


def questions(vignettes: Vignettes) -> tuple[list[int], list[tuple[int, int, int]]]:
    """Quatre vues dégagées par joueur et par fenêtre de 3 secondes."""
    fenetres = defaultdict(list)
    for rang in range(len(vignettes.fins)):
        fenetres[int(vignettes.groupe[rang]), int(vignettes.instant[rang] - 1) // FENETRE, int(vignettes.joueur[rang])].append(rang)
    rangs, cles = [], []
    for cle, vues in sorted(fenetres.items()):
        if len(vues) >= 4:
            vues.sort(key=lambda rang: vignettes.instant[rang])
            for quart in np.array_split(vues, 4):
                rangs.append(int(quart[vignettes.cache[quart].argmin()]))
                cles.append(cle)
    return rangs, cles


def noter(vecteurs: np.ndarray, cles: list[tuple[int, int, int]], noms: np.ndarray) -> dict:
    """Un joueur revu au moins 3 secondes plus tard est-il reconnu parmi tous les présents ?

    « sûres » : part des questions auxquelles on peut répondre en gardant 95 % de bonnes réponses,
    si le programme s'abstient quand deux joueurs se ressemblent trop, comme le fait l'arbitre.
    """
    par_fenetre = defaultdict(lambda: defaultdict(list))
    for vecteur, (extrait, fenetre, joueur) in zip(vecteurs, cles):
        par_fenetre[extrait, fenetre][joueur].append(vecteur)
    centres = {cle: {j: _centre(vues) for j, vues in joueurs.items()} for cle, joueurs in par_fenetre.items()}
    justes, avances, extraits = [], [], []
    for (extrait, avant), cherches in centres.items():
        for (autre, apres), presents in centres.items():
            if autre != extrait or abs(apres - avant) < ECART or len(presents) < 3:
                continue
            candidats, matrice = list(presents), np.stack(list(presents.values()))
            for joueur, vecteur in cherches.items():
                if joueur in presents:
                    scores = matrice @ vecteur
                    premier, second = np.argsort(-scores)[:2]
                    justes.append(candidats[premier] == joueur)
                    avances.append(scores[premier] - scores[second])
                    extraits.append(extrait)
    justes, extraits = np.array(justes), np.array(extraits)
    ordre = np.argsort(-np.array(avances))
    precision = np.cumsum(justes[ordre]) / np.arange(1, len(ordre) + 1)
    assez = np.flatnonzero(precision >= 0.95)
    detail = {str(noms[e]): round(float(justes[extraits == e].mean()), 3) for e in np.unique(extraits)}
    return {"reconnus": float(np.mean(list(detail.values()))), "sures": float((assez[-1] + 1) / len(ordre)) if len(assez) else 0.0,
            "questions": len(ordre), "detail": detail}


def _centre(vues: list[np.ndarray]) -> np.ndarray:
    centre = np.mean([v / np.linalg.norm(v) for v in vues], axis=0)
    return centre / np.linalg.norm(centre)


@torch.inference_mode()
def encoder(reseau, images: np.ndarray, appareil: str, normaliser=preparer) -> np.ndarray:
    morceaux = []
    for debut in range(0, len(images), 64):
        with precision(appareil):
            morceaux.append(reseau(normaliser(images[debut:debut + 64]).to(appareil)).float().cpu().numpy())
    return np.concatenate(morceaux)


def encoder_actuel(images: np.ndarray, appareil: str) -> np.ndarray:
    from reid import ReIDModel

    from suivi_joueur.apparence import ENCODEUR

    modele = ReIDModel.from_pretrained(ENCODEUR, device=appareil)
    moyenne, ecart = (torch.tensor(v).view(1, 3, 1, 1) for v in ((0.485, 0.456, 0.406), (0.229, 0.224, 0.225)))
    return encoder(modele._backbone, images, appareil, lambda lot: (preparer(lot) / 2 + 0.5 - moyenne) / ecart)


def precision(appareil: str):
    return torch.autocast(appareil, torch.float16 if appareil == "cuda" else torch.bfloat16)


# --- Entraînement --------------------------------------------------------------------------


def moyenne_mobile(lisse: Reseau, reseau: Reseau, pas: int) -> None:
    """Le modèle gardé est une moyenne des derniers pas, plus stable que le dernier."""
    garde = min(0.998, (1 + pas) / (10 + pas))
    with torch.no_grad():
        for ancien, nouveau in zip(lisse.state_dict().values(), reseau.state_dict().values()):
            if ancien.is_floating_point():
                ancien.lerp_(nouveau, 1 - garde)
            else:
                ancien.copy_(nouveau)


def enregistrer(contenu, chemin: Path) -> None:
    provisoire = chemin.with_suffix(".partiel")
    torch.save(contenu, provisoire)
    provisoire.replace(chemin)  # une coupure pendant l'écriture ne détruit pas la sauvegarde précédente


def main() -> None:
    from huggingface_hub import hf_hub_download
    from safetensors.torch import save_file

    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("dossier", type=Path)
    analyseur.add_argument("--sauvegarde", type=Path, help="dossier qui survit à une coupure, par exemple sur Google Drive")
    analyseur.add_argument("--taille", choices=["tiny", "small", "base"], default="small")
    analyseur.add_argument("--sources", nargs="+", choices=list(PARTS), default=list(PARTS))
    analyseur.add_argument("--groupes", type=int, default=4, help="extraits par lot ; 32 images chacun au plus")
    analyseur.add_argument("--total", type=int, default=3000, help="nombre de pas")
    analyseur.add_argument("--controle", type=int, default=300, help="noter et enregistrer tous les N pas")
    analyseur.add_argument("--vitesse", type=float, default=5e-5)
    arguments = analyseur.parse_args()
    sauvegarde = arguments.sauvegarde or arguments.dossier
    sauvegarde.mkdir(parents=True, exist_ok=True)
    appareil = "cuda" if torch.cuda.is_available() else "cpu"
    reglages = {"taille": arguments.taille, "sources": sorted(arguments.sources), "groupes": arguments.groupes,
                "total": arguments.total, "vitesse": arguments.vitesse}

    comparaison = Vignettes(arguments.dossier / "comparaison.npz")
    rangs, cles = questions(comparaison)
    a_reconnaitre = np.stack([au_ras(comparaison.image(rang)) for rang in rangs])
    resultats = sauvegarde / "resultats.json"
    notes = json.loads(resultats.read_text()) if resultats.is_file() else {}
    if "actuel" not in notes:
        notes["actuel"] = noter(encoder_actuel(a_reconnaitre, appareil), cles, comparaison.noms_groupes)
        resultats.write_text(json.dumps(notes, indent=1))
    afficher("Modèle actuel", notes["actuel"])

    torch.manual_seed(0)
    reseau, lisse = Reseau(arguments.taille, abandon=0.1), Reseau(arguments.taille).eval().requires_grad_(False)
    depart = hf_hub_download(SOLIDER.format(arguments.taille), "model.safetensors", revision=SOLIDER_VERSIONS[arguments.taille])
    poids_de_depart(reseau, Path(depart))
    lisse.load_state_dict(reseau.state_dict())
    reseau, lisse = reseau.to(appareil).train(), lisse.to(appareil)
    reseau.economie = appareil == "cuda"  # sans cela, un lot complet remplit les 15 Go d'un T4
    tete = [p for nom, p in reseau.named_parameters() if nom.startswith(("norme", "projection"))]
    corps = [p for nom, p in reseau.named_parameters() if not nom.startswith(("norme", "projection"))]
    vitesses = [arguments.vitesse, 10 * arguments.vitesse]
    optimiseur = torch.optim.AdamW([{"params": corps}, {"params": tete}], lr=arguments.vitesse, weight_decay=0.05)
    rythme = torch.optim.lr_scheduler.OneCycleLR(optimiseur, vitesses, total_steps=arguments.total, pct_start=0.1)
    echelle = torch.amp.GradScaler(appareil, enabled=appareil == "cuda")

    debut, etape = 0, sauvegarde / "reprise.pt"
    if etape.is_file():
        reprise = torch.load(etape, map_location=appareil, weights_only=True)
        if reprise["reglages"] != reglages:
            raise SystemExit(f"{etape} vient d'un autre réglage : {reprise['reglages']}. Changez --sauvegarde ou supprimez-le.")
        reseau.load_state_dict(reprise["reseau"])
        lisse.load_state_dict(reprise["lisse"])
        optimiseur.load_state_dict(reprise["optimiseur"])
        rythme.load_state_dict(reprise["rythme"])
        echelle.load_state_dict(reprise["echelle"])
        debut = reprise["pas"]
        print(f"Reprise au pas {debut} sur {arguments.total}")

    sources = {nom: Vignettes(arguments.dossier / f"{nom}.npz") for nom in arguments.sources}
    chrono, pertes = time.time(), []
    with ThreadPoolExecutor(4) as lecteurs, ThreadPoolExecutor(2) as avance:
        attente = [avance.submit(composer, sources, arguments.groupes, pas, lecteurs)
                   for pas in range(debut, min(debut + 3, arguments.total))]
        for pas in range(debut, arguments.total):
            images, etiquettes = attente.pop(0).result()
            if pas + 3 < arguments.total:
                attente.append(avance.submit(composer, sources, arguments.groupes, pas + 3, lecteurs))
            with precision(appareil):
                vecteurs = reseau(images.to(appareil, non_blocking=True))
            erreur = perte(vecteurs.float(), *(e.to(appareil) for e in etiquettes))
            optimiseur.zero_grad(set_to_none=True)
            echelle.scale(erreur).backward()
            echelle.unscale_(optimiseur)
            torch.nn.utils.clip_grad_norm_(reseau.parameters(), 5)
            echelle.step(optimiseur)
            echelle.update()
            rythme.step()
            moyenne_mobile(lisse, reseau, pas)
            pertes.append(erreur.item())
            fait = pas + 1
            if fait % 20 == 0:
                reste = (time.time() - chrono) / (fait - debut) * (arguments.total - fait) / 60
                print(f"Pas {fait}/{arguments.total}, perte {np.mean(pertes[-20:]):.3f}, reste {reste:.0f} min", flush=True)
            if fait % arguments.controle == 0 or fait == arguments.total:
                note = noter(encoder(lisse, a_reconnaitre, appareil), cles, comparaison.noms_groupes)
                notes[str(fait)] = note
                meilleur = max((n for n in notes if n != "actuel"), key=lambda n: notes[n]["reconnus"])
                afficher(f"Nouveau modèle, pas {fait}", note)
                if meilleur == str(fait):
                    etat = {nom: valeur.half() if valeur.is_floating_point() else valeur for nom, valeur in lisse.state_dict().items()}
                    save_file({nom: valeur.contiguous().cpu() for nom, valeur in etat.items()},
                              sauvegarde / f"apparence_{arguments.taille}.safetensors", {"taille": arguments.taille})
                resultats.write_text(json.dumps(notes, indent=1))
                enregistrer({"reglages": reglages, "pas": fait, "reseau": reseau.state_dict(), "lisse": lisse.state_dict(),
                             "optimiseur": optimiseur.state_dict(), "rythme": rythme.state_dict(),
                             "echelle": echelle.state_dict()}, etape)
    bilan(notes)


def afficher(nom: str, note: dict) -> None:
    print(f"{nom} : {note['reconnus']:.1%} de joueurs reconnus, {note['sures']:.1%} de réponses sûres", flush=True)


def bilan(notes: dict) -> None:
    meilleur = max((n for n in notes if n != "actuel"), key=lambda n: notes[n]["reconnus"])
    print(f"\n{'Extrait':<24}{'actuel':>10}{'nouveau':>10}")
    for extrait, avant in notes["actuel"]["detail"].items():
        print(f"{extrait:<24}{avant:>10.0%}{notes[meilleur]['detail'][extrait]:>10.0%}")
    afficher("\nModèle actuel", notes["actuel"])
    afficher(f"Meilleur nouveau modèle (pas {meilleur})", notes[meilleur])


if __name__ == "__main__":
    main()
