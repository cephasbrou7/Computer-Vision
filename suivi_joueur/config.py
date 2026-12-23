"""Lecture et validation du fichier de configuration YAML."""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from pathlib import Path

import yaml


@dataclass
class Cible:
    image: int = 0
    point: tuple[float, float] = (0.0, 0.0)
    # Points facultatifs (image, x, y) pour redonner le joueur quand il revient et n'est pas reconnu.
    rappels: list[tuple[int, float, float]] = field(default_factory=list)

    @property
    def points(self) -> list[tuple[int, tuple[float, float]]]:
        """Tous les points qui désignent le joueur : (image, (x, y))."""
        return [(self.image, self.point), *((int(image), (x, y)) for image, x, y in self.rappels)]


@dataclass
class Detection:
    modele: str = "medium"
    seuil: float = 0.25
    lot: int = 4
    poids: str | None = None


@dataclass
class Suivi:
    methode: str = "botsort"
    memoire_s: float = 2.0
    raccord_s: float = 1.0           # attente maximale entre deux morceaux d'une piste au même endroit
    confiance_forte: float = 0.5     # au-dessus, une détection est associée en premier
    confiance_nouvelle: float = 0.5  # au-dessus, une détection peut créer une piste


@dataclass
class Contour:
    actif: bool = True
    modele: str = "tiny"
    contact: float = 0.2  # IoU entre deux joueurs à partir duquel le contour vérifie le suivi


@dataclass
class Arbitre:
    actif: bool = True
    ressemblance: float = 0.80  # minimum pour réunir deux pistes (1 = identiques)
    ecart: float = 0.03         # avance exigée sur le deuxième candidat


@dataclass
class Rendu:
    largeur: int = 1280
    hauteur: int = 720
    zoom: float = 4.0
    lissage_s: float = 0.6
    assombrissement: float = 0.55
    silhouette: bool = True  # False : simple halo autour du joueur, sans calcul de contour


@dataclass
class Joueur:
    """Informations affichées dans la vidéo. Une information inconnue reste vide."""

    nom: str = ""
    numero: int | str = ""
    equipe: str = ""
    poste: str = ""
    competition: str = ""
    coin: str = "bas_gauche"  # ou bas_droite : place du bandeau au début et à la fin

    @property
    def etiquette(self) -> str:
        """Texte court affiché au-dessus du joueur."""
        return self.nom or (f"N° {self.numero}" if self.numero != "" else "")


@dataclass
class Config:
    video: Path
    sortie: Path
    cible: Cible = field(default_factory=Cible)
    detection: Detection = field(default_factory=Detection)
    suivi: Suivi = field(default_factory=Suivi)
    contour: Contour = field(default_factory=Contour)
    arbitre: Arbitre = field(default_factory=Arbitre)
    rendu: Rendu = field(default_factory=Rendu)
    joueur: Joueur = field(default_factory=Joueur)


def _section(classe, valeurs: dict | None, nom: str):
    valeurs = valeurs or {}
    inconnues = set(valeurs) - {f.name for f in fields(classe)}
    if inconnues:
        raise ValueError(f"Clé inconnue dans « {nom} » : {', '.join(sorted(inconnues))}")
    return classe(**valeurs)


def charger(chemin: str | Path) -> Config:
    brut = yaml.safe_load(Path(chemin).read_text(encoding="utf-8")) or {}
    sections = {"cible": Cible, "detection": Detection, "suivi": Suivi, "contour": Contour, "arbitre": Arbitre, "rendu": Rendu,
                "joueur": Joueur}
    for nom, classe in sections.items():
        brut[nom] = _section(classe, brut.get(nom), nom)
    for cle in ("video", "sortie"):
        if cle not in brut:
            raise ValueError(f"La clé « {cle} » manque dans {chemin}")
        brut[cle] = Path(brut[cle])
    config = _section(Config, brut, "configuration")
    config.cible.point = tuple(config.cible.point)
    if any(len(rappel) != 3 for rappel in config.cible.rappels):
        raise ValueError("Chaque élément de « cible.rappels » doit être [image, x, y]")
    if config.joueur.coin not in ("bas_gauche", "bas_droite"):
        raise ValueError(f"Coin inconnu : {config.joueur.coin} (choix : bas_gauche, bas_droite)")
    if config.rendu.largeur % 2 or config.rendu.hauteur % 2:
        raise ValueError("La largeur et la hauteur du rendu doivent être paires (codec H.264)")
    return config
