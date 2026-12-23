"""Questions posées à l'utilisateur quand le suivi hésite, et prise en compte des réponses.

Trois situations donnent une question :
- absence : le joueur est perdu, et des pistes sans propriétaire lui ressemblent ;
- retour : l'arbitre l'a retrouvé, mais sans grande certitude ;
- contact : après un contact, un autre joueur ressemble plus à la cible qu'elle-même.

L'utilisateur peut aussi montrer le joueur de lui-même quand il est perdu : c'est un rappel.

Tout se calcule à partir de tableaux : aucun modèle n'est appelé ici.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

from ..arbitre import memes_pistes
from ..cible import CONTACT
from ..geometrie import iou

RESSEMBLANCE_MINIMUM = 0.60  # en dessous, un candidat n'est pas proposé
RETOUR_CERTAIN = 0.90        # au-dessus, un retour n'est pas remis en question
AVANCE_CONTACT = 0.02        # avance que la cible doit garder sur l'autre joueur après un contact
DUREE_MINIMUM_S = 0.4        # une piste plus courte n'est pas proposée
ABSENCE_MINIMUM_S = 1.0      # une absence plus courte ne donne pas de question
FUSION_S = 0.6               # deux contacts plus proches forment un seul moment
CANDIDATS = 3
CHEVAUCHEMENT_TOLERE = 3     # images, comme dans l'arbitre
MEME_MOMENT = 5              # images d'écart entre une question et la réponse déjà donnée

Boite = tuple[float, float, float, float]


@dataclass
class Vue:
    """Un joueur sur une image. Reste valable même si les numéros de piste changent."""

    image: int
    boite: Boite


@dataclass
class Candidat:
    vue: Vue
    ressemblance: float
    propose: bool = False  # choix du programme si personne ne répond


@dataclass
class Question:
    genre: str       # absence, retour, contact ou rappel
    debut: int       # dernière image avant l'hésitation
    fin: int         # première image après
    reference: Vue   # dernière vue sûre du joueur
    candidats: list[Candidat] = field(default_factory=list)


@dataclass
class Reponse:
    question: Question
    choix: Vue | None  # None : aucun des joueurs montrés


@dataclass
class Suivi:
    """Résultat du suivi automatique, avant toute réponse."""

    pistes: np.ndarray           # (n, 7) : image, x1, y1, x2, y2, confiance, piste
    identites: dict[int, int]
    cible: int                   # piste désignée par le clic
    vues: np.ndarray             # (v, 7) : lignes de pistes qui ont une empreinte
    vecteurs: np.ndarray         # (v, d) : ces empreintes, normées
    ips: float
    nb_images: int

    def enregistrer(self, chemin: Path) -> None:
        np.savez_compressed(
            chemin, pistes=self.pistes, identites=np.array(list(self.identites.items())), cible=self.cible,
            vues=self.vues, vecteurs=self.vecteurs, ips=self.ips, nb_images=self.nb_images)

    @classmethod
    def lire(cls, chemin: Path) -> Suivi:
        with np.load(chemin) as c:
            return cls(c["pistes"], {int(a): int(b) for a, b in c["identites"]}, int(c["cible"]),
                       c["vues"], c["vecteurs"], float(c["ips"]), int(c["nb_images"]))


def appliquer(suivi: Suivi, reponses: list[Reponse]) -> tuple[np.ndarray, list[int]]:
    """Renvoie les pistes, renumérotées si besoin, et celles qui appartiennent au joueur."""
    pistes = suivi.pistes.copy()
    du_joueur = set(memes_pistes(suivi.identites, suivi.cible))
    for reponse in reponses:
        question = reponse.question
        choisie = piste_a(pistes, reponse.choix) if reponse.choix else None
        if choisie in du_joueur:
            continue
        propose = next((c.vue for c in question.candidats if c.propose), None)
        actuelle = piste_a(pistes, propose) if propose else None
        if question.genre == "contact":
            # Avant le contact, chaque piste était sur le bon joueur : seule la suite change.
            if actuelle in du_joueur:
                _couper(pistes, actuelle, question.fin)
            if choisie is not None:
                choisie = _couper(pistes, choisie, question.fin)
                # Les retours suivants avaient été décidés avec la mauvaise suite.
                du_joueur = {p for p in du_joueur if _periode(pistes, p)[0] < question.fin}
        elif question.genre == "retour":
            du_joueur.discard(actuelle)
        if choisie is None:
            continue
        for piste in [choisie, *_meme_identite(suivi, choisie)]:
            if _libre(pistes, piste, du_joueur):
                du_joueur.add(piste)
    return pistes, sorted(du_joueur)


def poser(suivi: Suivi, reponses: list[Reponse]) -> list[Question]:
    """Questions encore ouvertes, dans l'ordre du temps."""
    pistes, du_joueur = appliquer(suivi, reponses)
    empreintes = _Empreintes(suivi, pistes)
    questions = [*_contacts(suivi, pistes, du_joueur, empreintes),
                 *_retours(suivi, pistes, du_joueur, empreintes, reponses),
                 *_absences(suivi, pistes, du_joueur, empreintes, reponses)]
    ouvertes = [q for q in questions if not any(_meme_moment(q, r.question) for r in reponses)]
    return sorted(ouvertes, key=lambda q: q.fin)


def absences(suivi: Suivi, reponses: list[Reponse]) -> list[tuple[int, int]]:
    """Moments sans le joueur : (première image, dernière image). Il peut être hors de l'image ou perdu."""
    pistes, du_joueur = appliquer(suivi, reponses)
    return [(avant + 1, apres - 1) for avant, apres in _trous(suivi, pistes, du_joueur)]


def rappeler(suivi: Suivi, reponses: list[Reponse], choix: Vue) -> Question:
    """Prépare la réponse d'un utilisateur qui montre lui-même le joueur perdu."""
    pistes, du_joueur = appliquer(suivi, reponses)
    piste = piste_a(pistes, choix)
    if piste is None:
        raise ValueError("Aucun joueur suivi à cet endroit.")
    if not _libre(pistes, piste, set(du_joueur)):
        raise ValueError("Ce joueur est visible en même temps que celui que vous suivez : ce n'est pas lui.")
    images = np.unique(pistes[np.isin(pistes[:, 6], du_joueur), 0])
    avant, apres = images[images < choix.image], images[images > choix.image]
    return Question("rappel", int(avant.max(initial=-1)), int(apres.min(initial=suivi.nb_images)),
                    _vue_sure(pistes, du_joueur, choix.image))


def piste_a(pistes: np.ndarray, vue: Vue) -> int | None:
    """Piste qui passe à cet endroit de l'image."""
    presentes = pistes[pistes[:, 0] == vue.image]
    if len(presentes) == 0:
        return None
    scores = iou(np.array(vue.boite), presentes[:, 1:5])
    return int(presentes[scores.argmax(), 6]) if scores.max() >= 0.5 else None


def en_dictionnaire(question: Question) -> dict:
    return asdict(question)


def depuis_dictionnaire(brut: dict) -> Question:
    def vue(v: dict) -> Vue:
        return Vue(int(v["image"]), tuple(map(float, v["boite"])))

    return Question(
        brut["genre"], int(brut["debut"]), int(brut["fin"]), vue(brut["reference"]),
        [Candidat(vue(c["vue"]), float(c["ressemblance"]), bool(c["propose"])) for c in brut["candidats"]])


class _Empreintes:
    """Empreintes rangées selon les numéros de piste actuels."""

    def __init__(self, suivi: Suivi, pistes: np.ndarray) -> None:
        numeros = {tuple(ligne[:5]): int(ligne[6]) for ligne in pistes}
        self.vues, self.vecteurs = suivi.vues, suivi.vecteurs
        self.numeros = np.array([numeros.get(tuple(vue[:5]), -1) for vue in suivi.vues], dtype=int)

    def centre(self, du_joueur: list[int] | int, debut: float = -np.inf, fin: float = np.inf) -> np.ndarray | None:
        """Empreinte moyenne d'une ou plusieurs pistes, sur les images de `debut` à `fin`."""
        garde = np.isin(self.numeros, du_joueur) & (self.vues[:, 0] >= debut) & (self.vues[:, 0] <= fin)
        if not garde.any():
            return None
        moyenne = self.vecteurs[garde].mean(axis=0)
        return moyenne / np.linalg.norm(moyenne)


def _absences(
    suivi: Suivi, pistes: np.ndarray, du_joueur: list[int], empreintes: _Empreintes, reponses: list[Reponse],
) -> list[Question]:
    reference = empreintes.centre(du_joueur)
    if reference is None:
        return []
    refusees = {piste_a(pistes, c.vue) for r in reponses if r.choix is None for c in r.question.candidats}
    questions = []
    for avant, apres in _trous(suivi, pistes, du_joueur):
        candidats: dict[int, Candidat] = {}
        for piste in np.unique(pistes[(pistes[:, 0] > avant) & (pistes[:, 0] < apres), 6]).astype(int):
            debut, fin = _periode(pistes, piste)
            dans_le_trou = debut > avant - CHEVAUCHEMENT_TOLERE and fin < apres + CHEVAUCHEMENT_TOLERE
            if piste in refusees or not dans_le_trou or fin - debut < DUREE_MINIMUM_S * suivi.ips:
                continue
            _ajouter(candidats, suivi, pistes, piste, empreintes.centre(int(piste)), reference)
        if candidats:
            voisine = avant if avant >= 0 else apres
            questions.append(Question("absence", avant, apres, _vue_sure(pistes, du_joueur, voisine),
                                      _meilleurs(candidats)))
    return questions


def _trous(suivi: Suivi, pistes: np.ndarray, du_joueur: list[int]) -> list[tuple[int, int]]:
    """Absences assez longues : (dernière image avant, première image après)."""
    images = np.unique(pistes[np.isin(pistes[:, 6], du_joueur), 0])
    bornes = [-1, *map(int, images), suivi.nb_images]
    return [(avant, apres) for avant, apres in zip(bornes[:-1], bornes[1:])
            if apres - avant - 1 >= ABSENCE_MINIMUM_S * suivi.ips]


def _retours(
    suivi: Suivi, pistes: np.ndarray, du_joueur: list[int], empreintes: _Empreintes, reponses: list[Reponse],
) -> list[Question]:
    confirmees = {piste_a(pistes, r.choix) for r in reponses if r.choix}
    questions = []
    for piste in du_joueur:
        debut, fin = _periode(pistes, piste)
        avant = pistes[np.isin(pistes[:, 6], du_joueur) & (pistes[:, 0] < debut) & (pistes[:, 6] != piste)]
        if piste == suivi.cible or piste in confirmees or len(avant) == 0:
            continue
        autres = [p for p in du_joueur if p != piste]
        reference, centre = empreintes.centre(autres), empreintes.centre(piste)
        if reference is None or centre is None or centre @ reference >= RETOUR_CERTAIN:
            continue
        derniere = int(avant[:, 0].max())
        candidats = {piste: Candidat(_vue_nette(pistes, piste), float(centre @ reference), propose=True)}
        for rivale in np.unique(pistes[(pistes[:, 0] > derniere) & (pistes[:, 0] <= fin), 6]).astype(int):
            if rivale not in du_joueur and _periode(pistes, rivale)[0] > derniere - CHEVAUCHEMENT_TOLERE:
                _ajouter(candidats, suivi, pistes, rivale, empreintes.centre(int(rivale)), reference)
        questions.append(Question("retour", derniere, debut, _vue_sure(pistes, du_joueur, derniere), _meilleurs(candidats)))
    return questions


def _contacts(suivi: Suivi, pistes: np.ndarray, du_joueur: list[int], empreintes: _Empreintes) -> list[Question]:
    touches: dict[tuple[int, int], list[int]] = {}
    for ligne in pistes[np.isin(pistes[:, 6], du_joueur)]:
        autres = pistes[(pistes[:, 0] == ligne[0]) & (pistes[:, 6] != ligne[6])]
        for autre in autres[iou(ligne[1:5], autres[:, 1:5]) >= CONTACT] if len(autres) else []:
            touches.setdefault((int(ligne[6]), int(autre[6])), []).append(int(ligne[0]))
    questions = []
    for (piste, autre), images in touches.items():
        for groupe in np.split(images, np.flatnonzero(np.diff(images) > FUSION_S * suivi.ips) + 1):
            debut, fin = int(groupe[0]) - 1, int(groupe[-1]) + 1
            avant = empreintes.centre(du_joueur, fin=debut)
            apres, rival = empreintes.centre(piste, debut=fin), empreintes.centre(autre, debut=fin)
            if avant is None or apres is None or rival is None or avant @ rival < avant @ apres + AVANCE_CONTACT:
                continue
            questions.append(Question("contact", debut, fin, _vue_sure(pistes, du_joueur, debut), [
                Candidat(_vue_nette(pistes, piste, fin), float(avant @ apres), propose=True),
                Candidat(_vue_nette(pistes, autre, fin), float(avant @ rival))]))
    return questions


def _ajouter(candidats: dict[int, Candidat], suivi: Suivi, pistes: np.ndarray, piste: int,
             centre: np.ndarray | None, reference: np.ndarray) -> None:
    """Ajoute un candidat s'il ressemble assez. Un même joueur n'est montré qu'une fois."""
    if centre is None or centre @ reference < RESSEMBLANCE_MINIMUM:
        return
    identite = suivi.identites.get(int(piste), int(piste))
    if identite not in candidats or centre @ reference > candidats[identite].ressemblance:
        candidats[identite] = Candidat(_vue_nette(pistes, piste), float(centre @ reference))


def _meilleurs(candidats: dict[int, Candidat]) -> list[Candidat]:
    return sorted(candidats.values(), key=lambda c: (not c.propose, -c.ressemblance))[:CANDIDATS]


def _vue_sure(pistes: np.ndarray, du_joueur: list[int], image: int) -> Vue:
    """Vue nette du joueur la plus proche de cette image."""
    lignes = pistes[np.isin(pistes[:, 6], du_joueur)]
    proches = lignes[np.argsort(np.abs(lignes[:, 0] - image), kind="stable")[:15]]
    return _nette(pistes, proches)


def _vue_nette(pistes: np.ndarray, piste: int, debut: int = 0) -> Vue:
    """Vue nette d'une piste, parmi ses premières images après `debut`."""
    lignes = pistes[(pistes[:, 6] == piste) & (pistes[:, 0] >= debut)]
    return _nette(pistes, lignes[:25])


def _nette(pistes: np.ndarray, lignes: np.ndarray) -> Vue:
    def gene(ligne: np.ndarray) -> float:
        autres = pistes[(pistes[:, 0] == ligne[0]) & (pistes[:, 6] != ligne[6])]
        return (2 * iou(ligne[1:5], autres[:, 1:5]).max() if len(autres) else 0.0) - ligne[5]

    meilleure = min(lignes, key=gene)
    return Vue(int(meilleure[0]), tuple(map(float, meilleure[1:5])))


def _periode(pistes: np.ndarray, piste: int) -> tuple[int, int]:
    images = pistes[pistes[:, 6] == piste, 0]
    return int(images.min()), int(images.max())


def _couper(pistes: np.ndarray, piste: int, image: int) -> int:
    """Donne un nouveau numéro à la suite d'une piste, sur place. Renvoie ce numéro."""
    nouveau = int(pistes[:, 6].max()) + 1
    pistes[(pistes[:, 6] == piste) & (pistes[:, 0] >= image), 6] = nouveau
    return nouveau


def _meme_identite(suivi: Suivi, piste: int) -> list[int]:
    return memes_pistes(suivi.identites, piste) if piste in suivi.identites else []


def _libre(pistes: np.ndarray, piste: int, du_joueur: set[int]) -> bool:
    """Vrai si la piste existe et n'est pas visible en même temps que le joueur."""
    images = pistes[pistes[:, 6] == piste, 0]
    occupees = pistes[np.isin(pistes[:, 6], list(du_joueur)), 0]
    return len(images) > 0 and np.isin(images, occupees).sum() <= CHEVAUCHEMENT_TOLERE


def _meme_moment(a: Question, b: Question) -> bool:
    """Une question déjà posée ne revient pas, même si une réponse a décalé ses bornes."""
    return a.genre == b.genre and abs(a.debut - b.debut) <= MEME_MOMENT and abs(a.fin - b.fin) <= MEME_MOMENT
