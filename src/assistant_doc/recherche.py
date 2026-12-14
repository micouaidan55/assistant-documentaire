"""Recherche par mots-clés (BM25), filtrée par les droits AVANT le classement.

Filtrer avant, et non après, garantit deux choses :
- un passage interdit ne peut jamais sortir, même par erreur de classement ;
- on ne perd pas de place : les k résultats sont tous lisibles par la personne.
"""

import re
import unicodedata

from rank_bm25 import BM25Okapi

from .droits import peut_lire
from .index import Index
from .modeles import Passage, Utilisateur

_MOTS_VIDES = set("le la les un une des de du d l et ou a au aux en est sont pour par sur dans que qui quoi quel quelle quels quelles ce cette ces se sa son ses il elle on nous vous ils elles je tu ne pas plus y combien comment".split())


def mots(texte: str) -> list[str]:
    t = unicodedata.normalize("NFD", texte.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return [m for m in re.findall(r"[a-z0-9]+", t) if m not in _MOTS_VIDES]


def passages_lisibles(index: Index, utilisateur: Utilisateur) -> list[Passage]:
    return [p for p in index.passages.values() if peut_lire(utilisateur, p.acces)]


def chercher(index: Index, utilisateur: Utilisateur, question: str, k: int = 5) -> list[tuple[Passage, float]]:
    candidats = passages_lisibles(index, utilisateur)
    if not candidats:
        return []
    bm25 = BM25Okapi([mots(f"{p.titre} {p.texte}") for p in candidats])
    notes = bm25.get_scores(mots(question))
    classes = sorted(zip(candidats, notes), key=lambda x: x[1], reverse=True)
    return [(p, float(n)) for p, n in classes[:k] if n > 0]
