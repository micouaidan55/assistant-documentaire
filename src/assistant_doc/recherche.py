"""Recherche hybride filtrée par les droits AVANT tout classement.

1. on ne garde que les passages que la personne a le droit de lire ;
2. parmi eux, mots-clés (BM25) et sens (vecteurs) proposent des candidats ;
3. un reclasseur note chaque candidat par rapport à la question.

Filtrer avant, et non après, garantit deux choses :
- un passage interdit ne peut jamais sortir, ni être envoyé à Claude ;
- on ne perd pas de place : les k résultats sont tous lisibles par la personne.
"""

import re
import unicodedata

import numpy as np
from rank_bm25 import BM25Okapi

from .droits import peut_lire
from .index import Index
from .modeles import Passage, Utilisateur

_MOTS_VIDES = set("le la les un une des de du d l et ou a au aux en est sont pour par sur dans que qui quoi quel quelle quels quelles ce cette ces se sa son ses il elle on nous vous ils elles je tu ne pas plus y combien comment".split())

NB_CANDIDATS = 20  # par méthode (mots-clés, sens), avant reclassement
NB_PASSAGES = 6  # passages gardés après reclassement, envoyés à Claude


def mots(texte: str) -> list[str]:
    t = unicodedata.normalize("NFD", texte.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return [m for m in re.findall(r"[a-z0-9]+", t) if m not in _MOTS_VIDES]


def passages_lisibles(index: Index, utilisateur: Utilisateur) -> list[Passage]:
    return [p for p in index.passages.values() if peut_lire(utilisateur, p.acces)]


def _bm25(candidats: list[Passage], question: str, k: int) -> list[tuple[Passage, float]]:
    bm25 = BM25Okapi([mots(f"{p.titre} {p.texte}") for p in candidats])
    notes = bm25.get_scores(mots(question))
    classes = sorted(zip(candidats, notes), key=lambda x: x[1], reverse=True)
    return [(p, float(n)) for p, n in classes[:k] if n > 0]


def chercher(index: Index, utilisateur: Utilisateur, question: str, k: int = 5) -> list[tuple[Passage, float]]:
    """Mots-clés seuls (sans clé d'API) : sert aux tests et au script demander.py."""
    candidats = passages_lisibles(index, utilisateur)
    return _bm25(candidats, question, k) if candidats else []


def chercher_hybride(index: Index, vecteurs, utilisateur: Utilisateur, question: str, vectoriseur, reclasseur,
                     k: int = NB_PASSAGES) -> list[tuple[Passage, float]]:
    """Note de chaque passage gardé : celle du reclasseur, entre 0 et 1."""
    from .vecteurs import texte_a_vectoriser

    candidats = passages_lisibles(index, utilisateur)
    if not candidats:
        return []
    retenus = {p.id: p for p, _ in _bm25(candidats, question, NB_CANDIDATS)}

    avec_vecteur = [(p, vecteurs.vecteur(texte_a_vectoriser(p.titre, p.texte))) for p in candidats]
    avec_vecteur = [(p, v) for p, v in avec_vecteur if v is not None]
    if avec_vecteur:
        q = vectoriseur.vectoriser([question], "query")[0]
        sims = np.stack([v for _, v in avec_vecteur]) @ q
        for i in np.argsort(-sims, kind="stable")[:NB_CANDIDATS]:
            p = avec_vecteur[i][0]
            retenus[p.id] = p

    liste = list(retenus.values())
    classes = reclasseur.reclasser(question, [texte_a_vectoriser(p.titre, p.texte) for p in liste], k)
    return [(liste[i], note) for i, note in classes]
