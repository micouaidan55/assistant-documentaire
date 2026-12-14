"""Synchronise les espaces Confluence suivis dans l'index local.

Lance : uv run python scripts/synchroniser.py
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from assistant_doc.atlassian import client_atlassian  # noqa: E402
from assistant_doc.config import CHEMIN_INDEX, CHEMIN_VECTEURS, ESPACES_SUIVIS, lire_yaml, mode_droits  # noqa: E402
from assistant_doc.confluence import ConnecteurConfluence  # noqa: E402
from assistant_doc.index import Index  # noqa: E402
from assistant_doc.synchro import synchroniser  # noqa: E402
from assistant_doc.vecteurs import Vecteurs, VectoriseurVoyage, texte_a_vectoriser  # noqa: E402

debut = time.perf_counter()
connecteur = ConnecteurConfluence(client_atlassian(), ESPACES_SUIVIS, mode_droits(), lire_yaml("droits.yaml"))
index = Index(CHEMIN_INDEX)
rapport = synchroniser(connecteur, index)
textes = [texte_a_vectoriser(p.titre, p.texte) for p in index.passages.values()]
vecteurs = Vecteurs(CHEMIN_VECTEURS)
vecteurs.garder(textes)
nouveaux = vecteurs.completer(textes, VectoriseurVoyage())
vecteurs.enregistrer()
print(f"Droits lus depuis : {connecteur.mode_droits}")
print(f"Documents (pages et pièces jointes) : {rapport.resume()}")
print(f"Vecteurs : {nouveaux} passage(s) vectorisé(s), les autres déjà connus")
print(f"Index : {len(index.versions)} documents, {len(index.passages)} passages ({time.perf_counter() - debut:.1f} s)")
