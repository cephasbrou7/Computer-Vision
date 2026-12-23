"""Réseau d'apparence candidat : SOLIDER (Swin), spécialisé ensuite sur des joueurs.

SOLIDER a été préentraîné sur des millions d'images de personnes. Il est publié sous
licence Apache 2.0 (https://github.com/tinyvision/SOLIDER). Le réseau est construit avec
timm ; seuls ses poids d'origine demandent une conversion, faite dans `poids_de_depart`.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from torch.utils.checkpoint import checkpoint

HAUTEUR, LARGEUR = 256, 128
DIMENSION = 512
SEMANTIQUE = 0.2  # réglage conseillé par les auteurs pour reconnaître une personne


class Reseau(nn.Module):
    """Transforme des images de joueurs (n, 3, 256, 128) en vecteurs normés (n, 512)."""

    def __init__(self, taille: str = "small", abandon: float = 0.0) -> None:
        import timm

        super().__init__()
        self.taille = taille
        self.economie = False  # à l'entraînement : moins de mémoire, un peu plus de calcul, même résultat
        # always_partition garde des fenêtres de 7 x 7 partout, comme dans SOLIDER.
        self.swin = timm.create_model(f"swin_{taille}_patch4_window7_224", img_size=(HAUTEUR, LARGEUR), num_classes=0,
                                      drop_path_rate=abandon, always_partition=True)
        sortie = self.swin.num_features
        self.echelles = nn.ModuleList(nn.Linear(2, sortie // 4 * 2 ** i) for i in range(3))
        self.decalages = nn.ModuleList(nn.Linear(2, sortie // 4 * 2 ** i) for i in range(3))
        self.register_buffer("semantique", torch.tensor([[SEMANTIQUE, 1 - SEMANTIQUE]]))
        self.norme = nn.BatchNorm1d(sortie)
        self.projection = nn.Linear(sortie, DIMENSION, bias=False)

    def forward(self, images: torch.Tensor) -> torch.Tensor:
        x = self.swin.patch_embed(images)
        for rang, etage in enumerate(self.swin.layers):
            if rang:
                echelle, decalage = self.echelles[rang - 1](self.semantique), self.decalages[rang - 1](self.semantique)
                x = etage.downsample(x) * F.softplus(echelle)[:, None, None] + decalage[:, None, None]
                for bloc in etage.blocks:
                    x = checkpoint(bloc, x, use_reentrant=False) if self.economie and self.training else bloc(x)
            else:
                x = etage(x)
        x = self.swin.norm(x).mean((1, 2))
        return F.normalize(self.projection(self.norme(x)).float(), dim=1)


def charger(chemin: Path) -> Reseau:
    """Réseau entraîné par scripts/entrainer_apparence.py, prêt à servir."""
    from safetensors import safe_open

    with safe_open(chemin, "pt") as fichier:
        reseau = Reseau(fichier.metadata()["taille"])
        reseau.load_state_dict({nom: fichier.get_tensor(nom) for nom in fichier.keys()})
    return reseau.float().eval()


def poids_de_depart(reseau: Reseau, chemin: Path) -> None:
    """Lit les poids publics de SOLIDER, dont les noms et deux conventions diffèrent de timm."""
    from safetensors.torch import load_file

    noms = {"patch_embed.projection": "patch_embed.proj", "norm3.": "norm.", "attn.w_msa": "attn",
            "ffn.layers.0.0": "mlp.fc1", "ffn.layers.1": "mlp.fc2", "stages.": "layers."}
    origine = {nom.removeprefix("solider."): valeur for nom, valeur in load_file(chemin).items()}
    positions = {nom: valeur for nom, valeur in reseau.swin.named_buffers() if nom.endswith("relative_position_index")}
    etat = {}
    for nom, valeur in origine.items():
        if nom.endswith("position_index") or nom.startswith(("norm0.", "norm1.", "norm2.")):
            continue
        if nom.startswith("semantic_embed_"):
            sorte, rang, partie = nom.removeprefix("semantic_embed_").split(".")
            if int(rang) < 3:  # le dernier n'intervient pas dans la sortie
                couches = reseau.echelles if sorte == "w" else reseau.decalages
                getattr(couches[int(rang)], partie).data.copy_(valeur)
            continue
        if nom.endswith("position_bias_table"):  # même table, rangée dans un autre ordre
            avant = origine[nom.replace("bias_table", "index")].view(-1)
        for ancien, nouveau in noms.items():
            nom = nom.replace(ancien, nouveau)
        if nom.endswith("position_bias_table"):
            apres = positions[nom.replace("bias_table", "index")].view(-1)
            rangee = torch.empty_like(valeur)
            rangee[apres] = valeur[avant]
            valeur = rangee
        if ".downsample." in nom:  # timm réduit au début de l'étage suivant, et lit les 4 voisins par colonne
            morceaux = nom.split(".")
            morceaux[1] = str(int(morceaux[1]) + 1)
            nom = ".".join(morceaux)
            canaux = torch.arange(valeur.shape[-1] // 4) * 4
            valeur = valeur[..., torch.cat([canaux + 2 * h + l for l in (0, 1) for h in (0, 1)])]
        etat[nom] = valeur
    manque = reseau.swin.load_state_dict(etat, strict=False)
    oublies = [nom for nom in manque.missing_keys if not nom.endswith(("position_index", "attn_mask"))]
    if manque.unexpected_keys or oublies:
        raise ValueError(f"Poids SOLIDER incomplets : {oublies + manque.unexpected_keys}")


def preparer(images: np.ndarray) -> torch.Tensor:
    """Images BGR (n, 256, 128, 3) en uint8 vers l'entrée du réseau."""
    rvb = torch.from_numpy(np.ascontiguousarray(images[..., ::-1])).permute(0, 3, 1, 2)
    return rvb.float() / 127.5 - 1
