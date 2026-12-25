"""Précision et répartition des calculs selon le matériel."""

from __future__ import annotations

import contextlib
import queue
import threading
from collections.abc import Iterable, Iterator
from typing import TypeVar

T = TypeVar("T")
_FIN = object()


def en_avance(elements: Iterable[T], reserve: int) -> Iterator[T]:
    """Produit les mêmes éléments, dans le même ordre, mais les prépare dans un second fil d'exécution.

    Le contour avance ainsi pendant que l'image précédente est dessinée. `reserve` limite le nombre
    d'éléments prêts qui attendent, donc la mémoire. Une erreur du second fil est relancée ici.
    """
    prets: queue.Queue = queue.Queue(maxsize=reserve)
    arret = threading.Event()

    def deposer(element: object) -> bool:
        while not arret.is_set():
            try:
                prets.put(element, timeout=0.2)
                return True
            except queue.Full:
                continue
        return False

    def preparer() -> None:
        try:
            for element in elements:
                if not deposer((element, None)):
                    return
        except BaseException as erreur:  # noqa: BLE001 : transmise au fil principal
            deposer((None, erreur))
        else:
            deposer(_FIN)

    fil = threading.Thread(target=preparer, daemon=True)
    fil.start()
    try:
        while (recu := prets.get()) is not _FIN:
            element, erreur = recu
            if erreur is not None:
                raise erreur
            yield element
    finally:
        arret.set()
        fil.join()


def precision_rapide() -> contextlib.AbstractContextManager:
    """Sans GPU, calcule en bfloat16.

    Mesuré sur un Xeon : empreintes près de 40 fois plus rapides, contour 30 % plus rapide,
    pour des résultats presque identiques. Sur GPU, rien ne change.
    """
    import torch

    if torch.cuda.is_available():
        return contextlib.nullcontext()
    return torch.autocast("cpu", torch.bfloat16)


def precision_native() -> contextlib.AbstractContextManager:
    """Pour le contour et la lecture des numéros : bfloat16 seulement si le processeur le calcule vraiment.

    Sinon il l'imite, et ces deux réseaux deviennent plus de deux fois plus lents
    (contour : 18 s contre 8 s sur 16 images). Les empreintes, elles, y gagnent toujours.
    """
    import torch

    natif = ("_is_avx512_bf16_supported", "_is_amx_tile_supported")  # absents des anciennes versions de PyTorch
    if any(getattr(torch.cpu, nom, lambda: False)() for nom in natif):
        return precision_rapide()
    return contextlib.nullcontext()
