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
    apparence: bool = False          # BoT-SORT compare aussi l'aspect des joueurs proches, pas seulement leur position
    clic_confirme: bool = False      # le joueur cliqué est suivi même si le détecteur en doute (sous confiance_nouvelle)
    clic_contour: bool = False       # le contour vérifie quelle piste est sous le clic, quand un voisin cache le joueur


@dataclass
class Contour:
    actif: bool = True
    modele: str = "tiny"
    contact: float = 0.2  # IoU entre deux joueurs à partir duquel le contour vérifie le suivi


@dataclass
class Arbitre:
    actif: bool = True
    ressemblance: float = 0.80  # minimum pour réunir deux pistes (1 = identiques)
    ecart: float = 0.02         # avance exigée sur le deuxième candidat
    trajet: float = 0.0         # poids du trajet : avantage donné à la piste qui reprend là où l'autre s'arrête (0 = ignoré)
    meme_equipe: float = 0.65   # minimum pour croire deux pistes au même numéro ; deux adversaires peuvent le partager
    coupe_contact: float = 0.0  # IoU avec un voisin à partir duquel chaque piste est coupée avant la dernière réunion (0 = jamais)
    continuite: float = 0.0     # après cette coupe, avantage donné à deux morceaux de la même piste (0 = toutes les pistes à égalité)
    ecart_morceaux: float = 0.0  # après cette coupe, avance exigée sur le deuxième candidat ; sinon le morceau n'est pas montré
    # coupe (couper si coupe_contact est donné), actuel (sans coupe), deux : une vidéo de chaque, pour choisir à l'œil
    garder: str = "coupe"
    apparence: Path | None = None  # poids SOLIDER ; les seuils ci-dessus dépendent du modèle. Vide : OSNet


@dataclass
class Numeros:
    actif: bool = True


@dataclass
class Relais:
    """Second suivi, fait avec un autre détecteur. Il part du clic, et le suivi habituel prend la suite quand il perd le joueur."""

    poids: str | None = None         # poids RF-DETR du second détecteur ; vide : pas de relais
    confiance_nouvelle: float = 0.6  # remplace suivi.confiance_nouvelle pour ce suivi
    # relais, actuel (sans relais), deux : une vidéo de chaque, pour choisir à l'œil, ou controle : le suivi habituel
    # reste seul à montrer le joueur, et écrit PERDU quand le second suivi montre nettement un autre endroit.
    garder: str = "relais"
    alarme: bool = False  # avec relais ou deux : liste les moments où un autre suivi contredit le suivi habituel


@dataclass
class Rendu:
    largeur: int = 1280
    hauteur: int = 720
    zoom: float = 3.0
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


def _element(texte: str, aide: str, actif: bool = True) -> bool:
    """Élément à cocher. Le texte et l'aide sont repris tels quels par la page web."""
    return field(default=actif, metadata={"texte": texte, "aide": aide})


@dataclass
class Affichage:
    """Éléments dessinés dans la vidéo. Chacun peut être coupé sans toucher aux autres."""

    bandeau: bool = _element("Présentation au début", "Nom, numéro, équipe, poste et compétition pendant 3 secondes")
    etiquette: bool = _element("Étiquette au-dessus du joueur", "Son nom ou son numéro, et « à vérifier » en cas de doute")
    cercle: bool = _element("Cercle à ses pieds", "Repère discret pour le retrouver d'un coup d'œil")
    temps_ecran: bool = _element("Temps à l'écran", "Nombre de secondes où il est visible, compté en direct")
    joueurs_autour: bool = _element(
        "Joueurs autour de lui", "Aucun, 1 ou 2, 3 ou plus, à moins de 3 à 4 mètres environ. L'arbitre est compté s'il est tout près")
    zone_autour: bool = _element(
        "Zone autour de lui", "Dessine au sol la zone de comptage et marque les joueurs comptés", actif=False)
    reapparitions: bool = _element("Sorties et retours", "Depuis quand il est hors de vue, puis après combien de temps il est retrouvé")
    frise: bool = _element("Frise de présence", "Barre en bas de l'image : quand il est vu, à vérifier ou hors de vue")
    bilan: bool = _element("Bilan à la fin", "Temps à l'écran, passages et joueurs autour, pendant 4 secondes")


@dataclass
class Config:
    video: Path
    sortie: Path
    cible: Cible = field(default_factory=Cible)
    detection: Detection = field(default_factory=Detection)
    suivi: Suivi = field(default_factory=Suivi)
    contour: Contour = field(default_factory=Contour)
    arbitre: Arbitre = field(default_factory=Arbitre)
    numeros: Numeros = field(default_factory=Numeros)
    relais: Relais = field(default_factory=Relais)
    rendu: Rendu = field(default_factory=Rendu)
    joueur: Joueur = field(default_factory=Joueur)
    affichage: Affichage = field(default_factory=Affichage)


def _section(classe, valeurs: dict | None, nom: str):
    valeurs = valeurs or {}
    inconnues = set(valeurs) - {f.name for f in fields(classe)}
    if inconnues:
        raise ValueError(f"Clé inconnue dans « {nom} » : {', '.join(sorted(inconnues))}")
    return classe(**valeurs)


def charger(chemin: str | Path) -> Config:
    brut = yaml.safe_load(Path(chemin).read_text(encoding="utf-8")) or {}
    sections = {"cible": Cible, "detection": Detection, "suivi": Suivi, "contour": Contour, "arbitre": Arbitre,
                "numeros": Numeros, "relais": Relais, "rendu": Rendu,
                "joueur": Joueur, "affichage": Affichage}
    for nom, classe in sections.items():
        brut[nom] = _section(classe, brut.get(nom), nom)
    for cle in ("video", "sortie"):
        if cle not in brut:
            raise ValueError(f"La clé « {cle} » manque dans {chemin}")
        brut[cle] = Path(brut[cle])
    config = _section(Config, brut, "configuration")
    config.arbitre.apparence = Path(config.arbitre.apparence) if config.arbitre.apparence else None
    config.cible.point = tuple(config.cible.point)
    if any(len(rappel) != 3 for rappel in config.cible.rappels):
        raise ValueError("Chaque élément de « cible.rappels » doit être [image, x, y]")
    if config.joueur.coin not in ("bas_gauche", "bas_droite"):
        raise ValueError(f"Coin inconnu : {config.joueur.coin} (choix : bas_gauche, bas_droite)")
    if config.relais.garder not in ("relais", "actuel", "deux", "controle"):
        raise ValueError(f"relais.garder inconnu : {config.relais.garder} (choix : relais, actuel, deux, controle)")
    if config.arbitre.coupe_contact and not (config.arbitre.actif and config.numeros.actif):
        raise ValueError("arbitre.coupe_contact demande arbitre.actif et numeros.actif")
    if config.arbitre.continuite and not config.arbitre.coupe_contact:
        raise ValueError("arbitre.continuite ne sert qu'avec arbitre.coupe_contact")
    if config.arbitre.ecart_morceaux and not config.arbitre.coupe_contact:
        raise ValueError("arbitre.ecart_morceaux ne sert qu'avec arbitre.coupe_contact")
    if config.arbitre.coupe_contact and config.arbitre.apparence:
        raise ValueError("arbitre.coupe_contact n'est réglé que pour OSNet : laisser arbitre.apparence vide")
    if config.arbitre.garder not in ("coupe", "actuel", "deux"):
        raise ValueError(f"arbitre.garder inconnu : {config.arbitre.garder} (choix : coupe, actuel, deux)")
    if config.arbitre.garder == "deux" and not config.arbitre.coupe_contact:
        raise ValueError("arbitre.garder: deux demande arbitre.coupe_contact")
    if config.arbitre.garder == "deux" and config.relais.poids:
        raise ValueError("arbitre.garder: deux ne se combine pas avec le relais")
    if config.arbitre.garder == "actuel":
        config.arbitre.coupe_contact = config.arbitre.continuite = config.arbitre.ecart_morceaux = 0.0
    if config.rendu.largeur % 2 or config.rendu.hauteur % 2:
        raise ValueError("La largeur et la hauteur du rendu doivent être paires (codec H.264)")
    return config
