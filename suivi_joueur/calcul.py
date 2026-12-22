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
