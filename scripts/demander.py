"""Montre les passages qu'une personne reçoit pour une question.

Lance : uv run python scripts/demander.py camille "budget formation"
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from assistant_doc.config import CHEMIN_INDEX, utilisateurs  # noqa: E402
from assistant_doc.index import Index  # noqa: E402
from assistant_doc.recherche import chercher, passages_lisibles  # noqa: E402

if len(sys.argv) != 3:
    sys.exit("Usage : demander.py <paul|camille|sophie> \"question\"")
u = utilisateurs()[sys.argv[1]]
index = Index(CHEMIN_INDEX)
print(f"{u.nom} (groupes : {', '.join(sorted(u.groupes))}) peut lire "
      f"{len(passages_lisibles(index, u))} passages sur {len(index.passages)}.\n")
resultats = chercher(index, u, sys.argv[2], k=3)
if not resultats:
    print("Aucun passage lisible ne répond.")
for p, note in resultats:
    print(f"[{p.espace}] {p.titre} (note {note:.2f}, version {p.version})")
    print("   " + p.texte.replace("\n", "\n   ")[:400] + "\n")
