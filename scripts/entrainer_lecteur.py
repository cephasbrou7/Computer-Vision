"""Affine PARSeq sur des maillots et écrit les poids du lecteur de numéros.

Il n'est pas nécessaire de lancer ce script pour utiliser le programme.

    python scripts/entrainer_lecteur.py dossier_de_travail

Données : E-BARD JerseyNumberRecognition (CC BY 4.0), 2,2 Go. Chaque séquence montre un
joueur de basketball et porte son numéro, ou « nan » s'il est illisible. L'étiquette vaut
pour la séquence : sur une image donnée, le joueur peut être de dos ou masqué. La perte
accepte donc aussi, à un prix, la réponse « rien à lire ».
"""

from __future__ import annotations

import argparse
import glob
import random
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np
import torch
from PIL import Image, ImageDraw, ImageFont
from torch.nn import functional as F

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from suivi_joueur.calcul import precision_rapide  # noqa: E402
from suivi_joueur.lecteur import DEBUT, DIMENSION, HAUTEUR, LARGEUR, POIDS, Reseau, preparer  # noqa: E402

DONNEES = "GabrieleGiudici/E-BARD-JerseyNumberRecognition"
DONNEES_VERSION = "8de7f603eb350fc9f70de5d983e3ad3cbdf8edc7"
PARSEQ = "tysirai/PARSeq-STR"  # poids d'origine de PARSeq, au format safetensors
PARSEQ_VERSION = "ec4b12effcc1eef06ba16d13dfd0bec8922c85b0"
VUES = 8        # images gardées par séquence
COTE = 96       # taille des images préparées
EPOQUES = 5
SEQUENCES = 24  # par pas d'apprentissage, avec 3 vues chacune
AJOUTS = 16     # images de plus par pas, dont des numéros dessinés sur des maillots sans numéro
BLOCS_GELES = 4
PRIX_VIDE = 0.1
NOMS = {  # noms de PARSeq vers ceux de suivi_joueur/lecteur.py
    "nodes.model.encoder.patch_embed.proj": "patch", "nodes.model.encoder.pos_embed": "pos",
    "nodes.model.encoder.blocks": "blocs", "nodes.model.encoder.norm": "fin",
    "nodes.model.parseq.decoder.layers.0": "couche", "nodes.model.parseq.decoder.norm": "norm",
    "nodes.model.parseq.head": "tete", "nodes.model.parseq.pos_queries": "q",
    "nodes.model.parseq.text_embed.embedding": "mots",
}


def preparer_donnees(archive: Path, partie: str) -> tuple[np.ndarray, list[str]]:
    """Renvoie les hauts de corps (séquence, vue, 96, 96, 3) et le numéro de chaque séquence."""
    with zipfile.ZipFile(archive) as contenu:
        images = defaultdict(list)
        for nom in contenu.namelist():
            if nom.startswith("annotated/") and nom.endswith(".png"):
                images[nom.rsplit("/", 1)[0]].append(nom)
        maillots, numeros = [], []
        for ligne in contenu.read(f"{partie}.txt").decode().splitlines():
            dossier, _, numero = ligne.split()
            noms = sorted(images[dossier], key=lambda nom: int(nom.rsplit("_", 1)[1][:-4]))
            for rang in np.linspace(0, len(noms) - 1, VUES).astype(int):
                image = cv2.imdecode(np.frombuffer(contenu.read(noms[rang]), np.uint8), cv2.IMREAD_COLOR)
                hauteur = len(image)
                haut = image[int(0.02 * hauteur):max(int(0.68 * hauteur), int(0.02 * hauteur) + 2)]
                methode = cv2.INTER_AREA if len(haut) > COTE else cv2.INTER_LINEAR
                maillots.append(cv2.resize(haut, (COTE, COTE), interpolation=methode))
            numeros.append(numero)
    return np.stack(maillots).reshape(-1, VUES, COTE, COTE, 3), numeros


def reseau_de_depart(poids: Path) -> Reseau:
    from safetensors.torch import load_file

    etat = {}
    for nom, valeur in load_file(poids).items():
        for ancien, nouveau in NOMS.items():
            if nom.startswith(ancien):
                etat[nouveau + nom[len(ancien):]] = valeur
                break
    # PARSeq lit des images de 32 x 128 : agrandir la grille de positions pour lire 64 x 128.
    grille = etat["pos"].reshape(1, 8, 16, DIMENSION).permute(0, 3, 1, 2)
    grille = F.interpolate(grille, (HAUTEUR // 4, LARGEUR // 8), mode="bicubic", align_corners=False)
    etat["pos"] = grille.permute(0, 2, 3, 1).reshape(1, -1, DIMENSION)
    reseau = Reseau()
    reseau.load_state_dict(etat)
    for bloc in (reseau.patch, *reseau.blocs[:BLOCS_GELES]):
        bloc.requires_grad_(False)
    reseau.pos.requires_grad_(False)
    return reseau


def polices() -> list[str]:
    """Polices grasses de la machine et du projet, pour dessiner des numéros."""
    exclues = ("Mono", "Italic", "Oblique", "tlwg", "Symbol", "Emoji", "Math")
    systeme = [p for p in glob.glob("/usr/share/fonts/**/*.[to]tf", recursive=True)
               if "bold" in p.lower() and not any(mot in p for mot in exclues)]
    projet = Path(__file__).resolve().parent.parent / "suivi_joueur"
    return sorted(systeme) + sorted(map(str, projet.rglob("*.ttf")))


def dessiner_numero(maillot: np.ndarray, hasard: random.Random, choix: list[str]) -> tuple[np.ndarray, str]:
    numero = str(hasard.randint(0, 99))
    police = ImageFont.truetype(hasard.choice(choix), hasard.randint(20, 38))
    gauche, haut, droite, bas = police.getbbox(numero)
    x, y = hasard.randint(30, 66), hasard.randint(22, 58)
    fond = maillot[max(0, y - 8):y + 8, max(0, x - 8):x + 8].mean((0, 1))
    couleur = np.array([hasard.randint(0, 255) for _ in range(3)])
    if np.abs(fond - couleur).sum() < 200:
        couleur = np.where(fond > 127, 20, 240)
    calque = Image.new("L", (COTE, COTE))
    ImageDraw.Draw(calque).text(
        ((COTE - droite + gauche) / 2 - gauche, (COTE - bas + haut) / 2 - haut), numero, font=police, fill=255)
    milieu, largeur = COTE / 2, hasard.uniform(0.55, 1.1)
    tourner = cv2.getRotationMatrix2D((milieu, milieu), hasard.uniform(-12, 12), 1)
    incliner = np.float32([[largeur, hasard.uniform(-0.15, 0.15), milieu * (1 - largeur)], [0, 1, 0]])
    placer = np.float32([[1, 0, x - milieu], [0, 1, y - milieu]])
    masque = np.asarray(calque)
    for deformation in (tourner, incliner, placer):
        masque = cv2.warpAffine(masque, deformation, (COTE, COTE))
    part = masque[..., None] / 255.0
    return (maillot * (1 - part) + couleur * part).astype(np.uint8), numero


def deformer(maillot: np.ndarray, hasard: random.Random) -> np.ndarray:
    """Cadrage, taille, couleurs et flou variables, comme dans une retransmission."""
    haut, bas = 9 + hasard.uniform(-7, 7), 81 + hasard.uniform(-10, 12)
    gauche, droite = hasard.uniform(-4, 12), hasard.uniform(84, 100)
    tourner = cv2.getRotationMatrix2D(((gauche + droite) / 2, (haut + bas) / 2), hasard.uniform(-8, 8), 1)
    image = cv2.warpAffine(maillot, tourner, (COTE, COTE), borderMode=cv2.BORDER_REPLICATE)
    image = image[max(0, int(haut)):int(bas), max(0, int(gauche)):int(droite)]
    if hasard.random() < 0.5:
        taille = hasard.uniform(0.25, 0.8)
        image = cv2.resize(image, None, fx=taille, fy=taille, interpolation=cv2.INTER_AREA)
    image = cv2.resize(image, (LARGEUR, HAUTEUR), interpolation=cv2.INTER_LINEAR).astype(np.float32)
    if hasard.random() < 0.25:
        image = image[..., ::-1]
    if hasard.random() < 0.15:
        image = 255 - image
    teinte = np.array([hasard.uniform(-15, 15) for _ in range(3)])
    image = (image - 127) * hasard.uniform(0.6, 1.3) + 127 + hasard.uniform(-35, 35) + teinte
    if hasard.random() < 0.3:
        image = cv2.GaussianBlur(image, (0, 0), hasard.uniform(0.5, 1.8))
    return np.clip(image, 0, 255).astype(np.float32)


def perte(reseau: Reseau, images: torch.Tensor, numeros: list[str]) -> torch.Tensor:
    appareil = images.device
    lisible = torch.tensor([n != "nan" for n in numeros], device=appareil)
    double = torch.tensor([n != "nan" and len(n) == 2 for n in numeros], device=appareil)
    premier = torch.tensor([int(n[0]) + 1 if n != "nan" else 1 for n in numeros], device=appareil)
    second = torch.tensor([int(n[1]) + 1 if n != "nan" and len(n) == 2 else 1 for n in numeros], device=appareil)

    contexte = DIMENSION ** 0.5 * reseau.mots(torch.stack([torch.full_like(premier, DEBUT), premier, second], 1))
    contexte = torch.cat([contexte[:, :1], contexte[:, 1:] + reseau.q[:, :2]], 1)
    masque = torch.ones(3, 3, dtype=torch.bool, device=appareil).triu(1)  # un caractère ne voit pas les suivants
    sortie = reseau.couche(reseau.q[:, :3].expand(len(images), -1, -1), contexte, reseau.regarder(images), masque)
    log = reseau.tete(reseau.norm(sortie)).float().log_softmax(-1)

    rang = torch.arange(len(images), device=appareil)
    vide = log[:, 0, 0]
    numero = log[rang, 0, premier] + torch.where(double, log[rang, 1, second] + log[:, 2, 0], log[:, 1, 0])
    return torch.where(lisible, -torch.logaddexp(numero, vide + np.log(PRIX_VIDE)), -vide).mean()


def main() -> None:
    from huggingface_hub import hf_hub_download
    from safetensors.torch import save_file

    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("dossier", type=Path)
    analyseur.add_argument("--pas", type=int, help="s'arrêter après ce nombre de pas, pour un essai")
    arguments = analyseur.parse_args()
    archive = Path(hf_hub_download(
        DONNEES, "all.zip", repo_type="dataset", revision=DONNEES_VERSION, local_dir=arguments.dossier))
    depart = Path(hf_hub_download(PARSEQ, "model.safetensors", revision=PARSEQ_VERSION, local_dir=arguments.dossier))
    maillots, numeros = preparer_donnees(archive, "train")
    sans_numero = [i for i, numero in enumerate(numeros) if numero == "nan"]

    torch.manual_seed(0)
    hasard, choix = random.Random(0), polices()
    appareil = "cuda" if torch.cuda.is_available() else "cpu"
    reseau = reseau_de_depart(depart).to(appareil).train()
    vision = [p for nom, p in reseau.named_parameters() if nom.startswith(("blocs", "patch", "pos"))]
    lecture = [p for nom, p in reseau.named_parameters() if not nom.startswith(("blocs", "patch", "pos"))]
    optimiseur = torch.optim.AdamW([{"params": vision, "lr": 6e-5}, {"params": lecture, "lr": 1.2e-4}], weight_decay=0.02)
    total = EPOQUES * (len(maillots) // SEQUENCES)
    rythme = torch.optim.lr_scheduler.OneCycleLR(optimiseur, [6e-5, 1.2e-4], total_steps=total, pct_start=0.1)

    for pas in range(min(total, arguments.pas or total)):
        epoque, rang = divmod(pas, len(maillots) // SEQUENCES)
        ordre = np.random.RandomState(epoque).permutation(len(maillots))[rang * SEQUENCES:(rang + 1) * SEQUENCES]
        lot = [(deformer(maillots[i, vue], hasard), numeros[i]) for i in ordre for vue in hasard.sample(range(VUES), 3)]
        for _ in range(AJOUTS):
            i = hasard.choice(sans_numero) if hasard.random() < 0.6 else hasard.randrange(len(maillots))
            maillot, numero = maillots[i, hasard.randrange(VUES)], numeros[i]
            if numero == "nan":
                maillot, numero = dessiner_numero(maillot, hasard, choix)
            lot.append((deformer(maillot, hasard), numero))
        images = torch.from_numpy(np.stack([preparer(image) for image, _ in lot])).to(appareil)
        with precision_rapide():
            erreur = perte(reseau, images, [numero for _, numero in lot])
        optimiseur.zero_grad()
        erreur.backward()
        torch.nn.utils.clip_grad_norm_(reseau.parameters(), 5)
        optimiseur.step()
        rythme.step()
        if pas % 20 == 0:
            print(f"Pas {pas}/{total}, perte {erreur.item():.3f}", flush=True)

    sortie = arguments.dossier / POIDS.name  # à copier dans suivi_joueur/modeles/ pour l'utiliser
    save_file({nom: valeur.half().cpu().contiguous() for nom, valeur in reseau.state_dict().items()}, sortie)
    print(f"Poids : {sortie}")


if __name__ == "__main__":
    main()
