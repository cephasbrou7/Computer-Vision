"""Lecture du numéro sur l'image d'un maillot, avec PARSeq.

PARSeq (Bautista et Atienza, ECCV 2022, licence Apache 2.0) lit des mots dans des
photos. Ses poids ont été affinés sur des maillots par scripts/entrainer_lecteur.py.
Seule la partie utile à la lecture d'un ou deux chiffres est écrite ici.
"""

from __future__ import annotations

import math
from pathlib import Path

import cv2
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

HAUTEUR, LARGEUR = 64, 128  # image lue, en pixels
DIMENSION = 384
FIN, CHIFFRES, DEBUT = 0, slice(1, 11), 95  # jetons de PARSeq : fin du mot, 0 à 9, début du mot
LOT = 128
ADRESSE = "https://github.com/cephasbrou7/Computer-Vision/releases/download/poids-1/"
FICHIER = "parseq_maillots.safetensors"
EMPREINTE = "9e4f6e7f22b1213b"  # début du SHA-256 : un autre fichier est refusé


class _Attention(nn.Module):
    def __init__(self, tetes: int) -> None:
        super().__init__()
        self.tetes = tetes
        self.qkv = nn.Linear(DIMENSION, 3 * DIMENSION)
        self.proj = nn.Linear(DIMENSION, DIMENSION)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        n, longueur, _ = x.shape
        q, k, v = self.qkv(x).reshape(n, longueur, 3, self.tetes, -1).permute(2, 0, 3, 1, 4)
        return self.proj(F.scaled_dot_product_attention(q, k, v).transpose(1, 2).reshape(n, longueur, -1))


class _Bloc(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.norm1 = nn.LayerNorm(DIMENSION, eps=1e-6)
        self.attn = _Attention(tetes=6)
        self.norm2 = nn.LayerNorm(DIMENSION, eps=1e-6)
        self.mlp = nn.ModuleDict({"fc1": nn.Linear(DIMENSION, 4 * DIMENSION), "fc2": nn.Linear(4 * DIMENSION, DIMENSION)})

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = x + self.attn(self.norm1(x))
        return x + self.mlp["fc2"](F.gelu(self.mlp["fc1"](self.norm2(x))))


class _Decodeur(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.self_attn = nn.MultiheadAttention(DIMENSION, 12, batch_first=True)
        self.cross_attn = nn.MultiheadAttention(DIMENSION, 12, batch_first=True)
        self.linear1 = nn.Linear(DIMENSION, 4 * DIMENSION)
        self.linear2 = nn.Linear(4 * DIMENSION, DIMENSION)
        self.norm1, self.norm2, self.norm_q, self.norm_c = (nn.LayerNorm(DIMENSION) for _ in range(4))

    def forward(self, question: torch.Tensor, deja_lu: torch.Tensor, image: torch.Tensor,
                masque: torch.Tensor | None = None) -> torch.Tensor:
        deja_lu = self.norm_c(deja_lu)
        x = question + self.self_attn(self.norm_q(question), deja_lu, deja_lu, attn_mask=masque, need_weights=False)[0]
        x = x + self.cross_attn(self.norm1(x), image, image, need_weights=False)[0]
        return x + self.linear2(F.gelu(self.linear1(self.norm2(x))))


class Reseau(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.patch = nn.Conv2d(3, DIMENSION, (4, 8), (4, 8))
        self.pos = nn.Parameter(torch.zeros(1, (HAUTEUR // 4) * (LARGEUR // 8), DIMENSION))
        self.blocs = nn.ModuleList(_Bloc() for _ in range(12))
        self.fin = nn.LayerNorm(DIMENSION, eps=1e-6)
        self.couche = _Decodeur()
        self.norm = nn.LayerNorm(DIMENSION)
        self.tete = nn.Linear(DIMENSION, 95)
        self.q = nn.Parameter(torch.zeros(1, 26, DIMENSION))
        self.mots = nn.Embedding(97, DIMENSION)

    def regarder(self, images: torch.Tensor) -> torch.Tensor:
        x = self.patch(images).flatten(2).transpose(1, 2) + self.pos
        for bloc in self.blocs:
            x = bloc(x)
        return self.fin(x)

    def suite(self, vu: torch.Tensor, jetons: torch.Tensor) -> torch.Tensor:
        """Probabilité de chaque caractère après ceux déjà lus."""
        rang = jetons.shape[1] - 1
        contexte = math.sqrt(DIMENSION) * self.mots(jetons)
        contexte = torch.cat([contexte[:, :1], contexte[:, 1:] + self.q[:, :rang]], dim=1)
        sortie = self.couche(self.q[:, rang:rang + 1].expand(len(jetons), -1, -1), contexte, vu)
        return self.tete(self.norm(sortie))[:, 0].float().softmax(-1)


class Lecteur:
    def __init__(self) -> None:
        from safetensors.torch import load_file

        self._appareil = "cuda" if torch.cuda.is_available() else "cpu"
        self._reseau = Reseau()
        self._reseau.load_state_dict({nom: valeur.float() for nom, valeur in load_file(_poids()).items()})
        self._reseau.eval().to(self._appareil)

    @torch.inference_mode()
    def lire(self, maillots: list[np.ndarray]) -> list[tuple[str, float]]:
        """Renvoie le numéro le plus probable de chaque maillot et sa probabilité.

        Le réseau peut aussi répondre « rien à lire » : la probabilité du numéro est alors faible.
        """
        from .calcul import precision_rapide

        lus: list[tuple[str, float]] = []
        for debut in range(0, len(maillots), LOT):
            images = torch.from_numpy(np.stack([preparer(m) for m in maillots[debut:debut + LOT]])).to(self._appareil)
            with precision_rapide():
                vu = self._reseau.regarder(images)
                jetons = torch.full((len(images), 1), DEBUT, device=self._appareil)
                p1, premier = self._reseau.suite(vu, jetons)[:, CHIFFRES].max(1)
                jetons = torch.cat([jetons, premier[:, None] + 1], dim=1)
                suite = self._reseau.suite(vu, jetons)
                p2, second = suite[:, CHIFFRES].max(1)
                fin = self._reseau.suite(vu, torch.cat([jetons, second[:, None] + 1], dim=1))[:, FIN]
            un, deux = p1 * suite[:, FIN], p1 * p2 * fin
            for a, b, seul, double in zip(premier.tolist(), second.tolist(), un.tolist(), deux.tolist()):
                lus.append((f"{a}{b}", double) if double > seul else (f"{a}", seul))
        return lus


def _poids() -> Path:
    from torch.hub import download_url_to_file, get_dir

    chemin = Path(get_dir()) / "checkpoints" / FICHIER
    if not chemin.is_file():
        chemin.parent.mkdir(parents=True, exist_ok=True)
        download_url_to_file(ADRESSE + FICHIER, str(chemin), hash_prefix=EMPREINTE)
    return chemin


def preparer(maillot: np.ndarray) -> np.ndarray:
    methode = cv2.INTER_AREA if maillot.shape[0] > HAUTEUR else cv2.INTER_LINEAR
    image = cv2.resize(maillot, (LARGEUR, HAUTEUR), interpolation=methode)
    return image[..., ::-1].transpose(2, 0, 1).astype(np.float32) / 127.5 - 1
