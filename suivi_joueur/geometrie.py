"""Calculs sur les boîtes (x1, y1, x2, y2)."""

from __future__ import annotations

import numpy as np


def iou(boite: np.ndarray, boites: np.ndarray) -> np.ndarray:
    """Part commune entre une boîte et chacune des autres, de 0 à 1."""
    coin1 = np.maximum(boite[:2], boites[:, :2])
    coin2 = np.minimum(boite[2:], boites[:, 2:])
    commun = np.prod(np.clip(coin2 - coin1, 0, None), axis=1)
    aire = np.prod(boite[2:] - boite[:2])
    aires = np.prod(boites[:, 2:] - boites[:, :2], axis=1)
    return commun / (aire + aires - commun)


def part_commune(boite: np.ndarray, boites: np.ndarray) -> np.ndarray:
    """Part de la plus petite boîte contenue dans l'autre.

    Contrairement à l'IoU, elle reste élevée quand un joueur à moitié caché réapparaît en entier.
    """
    coin1 = np.maximum(boite[:2], boites[:, :2])
    coin2 = np.minimum(boite[2:], boites[:, 2:])
    commun = np.prod(np.clip(coin2 - coin1, 0, None), axis=1)
    return commun / np.minimum(np.prod(boite[2:] - boite[:2]), np.prod(boites[:, 2:] - boites[:, :2], axis=1))


def lisser(valeurs: np.ndarray, sigma: float, coupures: tuple[int, ...] = ()) -> np.ndarray:
    """Moyenne pondérée centrée : pas de retard, car toute la vidéo est connue. Chaque plan est lissé à part."""
    if coupures:
        return np.concatenate([lisser(morceau, sigma) for morceau in np.split(valeurs, coupures)])
    if sigma <= 0:
        return valeurs
    rayon = int(np.ceil(3 * sigma))
    poids = np.exp(-0.5 * (np.arange(-rayon, rayon + 1) / sigma) ** 2)
    return np.convolve(np.pad(valeurs, rayon, mode="edge"), poids / poids.sum(), mode="valid")
