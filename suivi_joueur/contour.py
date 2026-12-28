"""Module 3 : contour des joueurs avec SAM 2.1.

SAM 2.1 suit la silhouette d'un joueur d'image en image. Il reste sur le bon
joueur quand deux boîtes se confondent, là où le suivi par boîtes se trompe.
Il travaille sur une petite zone recadrée autour des joueurs, ce qui les
agrandit et limite le calcul.
"""

from __future__ import annotations

import contextlib
import io
import tempfile
from pathlib import Path

import cv2
import numpy as np

from .calcul import precision_native

ADRESSE = "https://dl.fbaipublicfiles.com/segment_anything_2/092824/"
MODELES = {  # nom : (configuration, poids)
    "tiny": ("configs/sam2.1/sam2.1_hiera_t.yaml", "sam2.1_hiera_tiny.pt"),
    "small": ("configs/sam2.1/sam2.1_hiera_s.yaml", "sam2.1_hiera_small.pt"),
    "base": ("configs/sam2.1/sam2.1_hiera_b+.yaml", "sam2.1_hiera_base_plus.pt"),
}
TRANCHE = 25       # images entre deux recentrages, quand on suit un joueur depuis un point
RESOLUTION = 512  # côté de l'image vue par SAM ; la zone recadrée est plus petite


class Contoureur:
    def __init__(self, modele: str) -> None:
        import torch
        from sam2.build_sam import build_sam2_video_predictor

        if modele not in MODELES:
            raise ValueError(f"Modèle de contour inconnu : {modele} (choix : {', '.join(MODELES)})")
        configuration, fichier = MODELES[modele]
        self._torch = torch
        appareil = "cuda" if torch.cuda.is_available() else "cpu"
        self._modele = build_sam2_video_predictor(
            configuration, str(_poids(fichier)), device=appareil,
            hydra_overrides_extra=[f"++model.image_size={RESOLUTION}"],
        )

    def suivre(
        self, images: list[np.ndarray], centres: np.ndarray, rayon: int,
        reperes: dict[int, dict[int, np.ndarray]],
    ) -> list[dict[int, np.ndarray]]:
        """Suit des joueurs sur des images consécutives.

        `centres` donne le centre (x, y) de la zone recadrée à chaque image.
        `reperes[rang][joueur]` est une boîte connue, au moins sur la première image.
        Renvoie, par image et par joueur, un masque de la zone recadrée.
        """
        coins = coins_zone(centres, rayon)
        # SAM affiche plusieurs barres de progression par appel : elles sont masquées.
        silence = contextlib.redirect_stderr(io.StringIO())
        with tempfile.TemporaryDirectory() as dossier, self._torch.inference_mode(), precision_native(), silence:
            for rang, (image, coin) in enumerate(zip(images, coins)):
                cv2.imwrite(f"{dossier}/{rang:05d}.jpg", _decouper(image, coin, rayon))
            etat = self._modele.init_state(dossier, offload_video_to_cpu=True)
            for rang, boites in reperes.items():
                for joueur, boite in boites.items():
                    self._modele.add_new_points_or_box(etat, rang, joueur, box=boite - np.tile(coins[rang], 2))
            return [
                {joueur: (scores[0] > 0).cpu().numpy() for joueur, scores in zip(joueurs, masques)}
                for _, joueurs, masques in self._modele.propagate_in_video(etat)
            ]


    def suivre_point(
        self, images: list[np.ndarray], point: tuple[float, float], rayon: int, boite: np.ndarray | None = None,
    ) -> list[tuple[np.ndarray, np.ndarray]]:
        """Suit le joueur qui se trouve sous un point de la première image. `boite` est sa boîte, si on la connaît.

        Renvoie, par image, un masque de la zone recadrée et le coin (x, y) de cette zone. La zone est recentrée sur
        le joueur toutes les TRANCHE images. La liste s'arrête si le joueur disparaît.
        """
        sorties: list[tuple[np.ndarray, np.ndarray]] = []
        centre, depart = np.array(point, float), None
        silence = contextlib.redirect_stderr(io.StringIO())
        with self._torch.inference_mode(), precision_native(), silence:
            for debut in range(0, len(images), TRANCHE):
                coin = np.round(centre).astype(int) - rayon
                # Une image de plus : son masque sert de départ à la tranche suivante.
                with tempfile.TemporaryDirectory() as dossier:
                    for rang, image in enumerate(images[debut:debut + TRANCHE + 1]):
                        cv2.imwrite(f"{dossier}/{rang:05d}.jpg", _decouper(image, coin, rayon))
                    etat = self._modele.init_state(dossier, offload_video_to_cpu=True)
                if depart is None and boite is not None:
                    self._modele.add_new_points_or_box(etat, 0, 0, box=np.asarray(boite) - np.tile(coin, 2))
                elif depart is None:
                    self._modele.add_new_points_or_box(
                        etat, 0, 0, points=np.array([centre - coin], np.float32), labels=np.array([1], np.int32))
                else:
                    masque, ancien = depart
                    decale = _decouper(masque.astype(np.uint8), coin - ancien, rayon)
                    self._modele.add_new_mask(etat, 0, 0, mask=self._torch.from_numpy(decale > 0))
                masques = [(scores[0, 0] > 0).cpu().numpy() for _, _, scores in self._modele.propagate_in_video(etat)]
                sorties += [(masque, coin) for masque in masques[:TRANCHE]]
                if len(masques) <= TRANCHE or not masques[-1].any():
                    break
                depart = masques[-1], coin
                lignes, colonnes = np.nonzero(masques[-1])
                centre = np.array([colonnes.mean(), lignes.mean()]) + coin
        return sorties


def coins_zone(centres: np.ndarray, rayon: int) -> np.ndarray:
    """Coin haut gauche, en pixels entiers, de la zone recadrée à chaque image."""
    return np.round(centres).astype(int) - rayon


def boite_du_masque(masque: np.ndarray, coin: np.ndarray) -> np.ndarray | None:
    """Boîte du masque dans les coordonnées de l'image complète."""
    lignes, colonnes = np.nonzero(masque)
    if len(lignes) == 0:
        return None
    x, y = coin
    return np.array([colonnes.min() + x, lignes.min() + y, colonnes.max() + 1 + x, lignes.max() + 1 + y], float)


def _decouper(image: np.ndarray, coin: np.ndarray, rayon: int) -> np.ndarray:
    decalage = np.array([[1, 0, -coin[0]], [0, 1, -coin[1]]], dtype=np.float32)
    return cv2.warpAffine(image, decalage, (2 * rayon, 2 * rayon))


def _poids(fichier: str) -> Path:
    from torch.hub import download_url_to_file, get_dir

    chemin = Path(get_dir()) / "checkpoints" / fichier
    if not chemin.is_file():
        chemin.parent.mkdir(parents=True, exist_ok=True)
        download_url_to_file(ADRESSE + fichier, str(chemin))
    return chemin
