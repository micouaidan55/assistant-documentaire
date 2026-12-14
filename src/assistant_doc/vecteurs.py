"""Recherche par le sens : vecteurs Voyage (repris du moteur assistant-rh-pme).

Les vecteurs sont rangés par empreinte du texte : un passage inchangé n'est
jamais revectorisé, ce qui garde la synchro incrémentale bon marché.
"""

import hashlib
import os
from pathlib import Path
from typing import Literal, Protocol

import numpy as np
from dotenv import load_dotenv

MODELE_EMBEDDING = "voyage-4"
TAILLE_LOT = 128


class Vectoriseur(Protocol):
    def vectoriser(self, textes: list[str], type_entree: Literal["document", "query"]) -> np.ndarray: ...


def _normaliser(m: np.ndarray) -> np.ndarray:
    normes = np.linalg.norm(m, axis=1, keepdims=True)
    return m / np.where(normes == 0, 1, normes)


class VectoriseurVoyage:
    def __init__(self, modele: str = MODELE_EMBEDDING):
        import voyageai

        load_dotenv()
        self._client = voyageai.Client(api_key=os.environ["VOYAGE_API_KEY"])
        self._modele = modele

    def vectoriser(self, textes, type_entree):
        blocs: list[list[float]] = []
        for i in range(0, len(textes), TAILLE_LOT):
            r = self._client.embed(textes[i:i + TAILLE_LOT], model=self._modele, input_type=type_entree)
            blocs.extend(r.embeddings)
        return _normaliser(np.array(blocs, dtype=np.float32))


def texte_a_vectoriser(titre: str, texte: str) -> str:
    return f"{titre}\n{texte}"


def empreinte(texte: str) -> str:
    return hashlib.sha1(texte.encode()).hexdigest()


class Vecteurs:
    """Empreinte du texte → vecteur, enregistré dans un fichier .npz."""

    def __init__(self, chemin: Path | None = None):
        self.chemin = chemin
        self.par_empreinte: dict[str, np.ndarray] = {}
        if chemin and chemin.exists():
            d = np.load(chemin, allow_pickle=False)
            self.par_empreinte = dict(zip(d["cles"].tolist(), d["vecteurs"]))

    def completer(self, textes: list[str], vectoriseur: Vectoriseur) -> int:
        """Vectorise les textes qui n'ont pas encore de vecteur ; renvoie leur nombre."""
        manquants = sorted({t for t in textes if empreinte(t) not in self.par_empreinte})
        if manquants:
            for t, v in zip(manquants, vectoriseur.vectoriser(manquants, "document")):
                self.par_empreinte[empreinte(t)] = v
        return len(manquants)

    def garder(self, textes: list[str]) -> None:
        """Oublie les vecteurs des passages qui ne sont plus dans l'index."""
        a_garder = {empreinte(t) for t in textes}
        self.par_empreinte = {k: v for k, v in self.par_empreinte.items() if k in a_garder}

    def vecteur(self, texte: str) -> np.ndarray | None:
        return self.par_empreinte.get(empreinte(texte))

    def enregistrer(self) -> None:
        if not self.chemin:
            return
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        cles = list(self.par_empreinte)
        m = np.stack([self.par_empreinte[k] for k in cles]) if cles else np.zeros((0, 0), np.float32)
        provisoire = self.chemin.with_name(self.chemin.stem + ".tmp.npz")
        np.savez(provisoire, cles=np.array(cles), vecteurs=m)
        provisoire.replace(self.chemin)
