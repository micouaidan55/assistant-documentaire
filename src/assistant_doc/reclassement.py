"""Reclassement des candidats par un modèle dédié (Voyage rerank), repris du moteur assistant-rh-pme."""

import os
from typing import Protocol

from dotenv import load_dotenv

MODELE_RERANK = "rerank-2.5"


class Reclasseur(Protocol):
    def reclasser(self, question: str, textes: list[str], top_k: int) -> list[tuple[int, float]]: ...


class ReclasseurVoyage:
    def __init__(self, modele: str = MODELE_RERANK):
        import voyageai

        load_dotenv()
        self._client = voyageai.Client(api_key=os.environ["VOYAGE_API_KEY"])
        self._modele = modele

    def reclasser(self, question, textes, top_k):
        if not textes:
            return []
        r = self._client.rerank(question, textes, model=self._modele, top_k=top_k)
        return [(x.index, float(x.relevance_score)) for x in r.results]
