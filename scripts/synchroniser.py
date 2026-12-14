"""Synchronise les espaces Confluence suivis, puis la bibliothèque SharePoint si config/sharepoint.yaml en nomme une.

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
print(f"Confluence : {rapport.resume()}")

sp = lire_yaml("sharepoint.yaml")
if sp.get("hote"):
    from assistant_doc.microsoft import client_graph
    from assistant_doc.sharepoint import ConnecteurSharePoint, trouver_bibliotheque

    graph = client_graph()
    drive = trouver_bibliotheque(graph, sp["hote"], sp["site"], sp["bibliotheque"])
    connecteur_sp = ConnecteurSharePoint(graph, drive, sp["nom_affiche"], sp.get("groupes", {}),
                                         CHEMIN_INDEX.parent / "etat_sharepoint.json")
    print(f"SharePoint : {synchroniser(connecteur_sp, index).resume()}")
else:
    print("SharePoint : non configuré (config/sharepoint.yaml), ignoré")
textes = [texte_a_vectoriser(p.titre, p.texte) for p in index.passages.values()]
vecteurs = Vecteurs(CHEMIN_VECTEURS)
vecteurs.garder(textes)
nouveaux = vecteurs.completer(textes, VectoriseurVoyage())
vecteurs.enregistrer()
print(f"Droits lus depuis : {connecteur.mode_droits}")
print(f"Vecteurs : {nouveaux} passage(s) vectorisé(s), les autres déjà connus")
print(f"Index : {len(index.versions)} documents, {len(index.passages)} passages ({time.perf_counter() - debut:.1f} s)")
