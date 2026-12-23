"""Précision des calculs selon le matériel."""

from __future__ import annotations

import contextlib


def precision_rapide() -> contextlib.AbstractContextManager:
    """Sans GPU, calcule en bfloat16.

    Mesuré sur un Xeon : empreintes près de 40 fois plus rapides, contour 30 % plus rapide,
    pour des résultats presque identiques. Sur GPU, rien ne change.
    """
    import torch

    if torch.cuda.is_available():
        return contextlib.nullcontext()
    return torch.autocast("cpu", torch.bfloat16)


def precision_contour() -> contextlib.AbstractContextManager:
    """Comme `precision_rapide`, mais seulement si le processeur calcule vraiment en bfloat16.

    Sinon il l'imite, et le contour devient deux fois plus lent (18 s contre 8 s sur 16 images).
    """
    import torch

    natif = ("_is_avx512_bf16_supported", "_is_amx_tile_supported")  # absents des anciennes versions de PyTorch
    if any(getattr(torch.cpu, nom, lambda: False)() for nom in natif):
        return precision_rapide()
    return contextlib.nullcontext()
