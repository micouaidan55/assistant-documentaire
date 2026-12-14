"""Pose une question au nom d'une personne de la démo et montre la réponse citée.

Lance : uv run python scripts/demander.py camille "Quel est le budget formation ?"
        uv run python scripts/demander.py paul "question" --signaler   (refus → ticket Jira « document manquant »)
        uv run python scripts/demander.py camille "budget formation" --sans-claude   (passages seulement, gratuit)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from assistant_doc.config import CHEMIN_INDEX, utilisateurs  # noqa: E402
from assistant_doc.index import Index  # noqa: E402
from assistant_doc.recherche import chercher, passages_lisibles  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
if len(args) != 2:
    sys.exit('Usage : demander.py <paul|camille|sophie> "question" [--sans-claude]')
u = utilisateurs()[args[0]]
question = args[1]

if "--sans-claude" in sys.argv:
    index = Index(CHEMIN_INDEX)
    print(f"{u.nom} peut lire {len(passages_lisibles(index, u))} passages sur {len(index.passages)}.\n")
    for p, note in chercher(index, u, question, k=3):
        print(f"[{p.espace}] {p.titre} (note {note:.2f})\n   " + p.texte.replace("\n", "\n   ")[:400] + "\n")
    sys.exit()

from assistant_doc.assistant import charger_assistant  # noqa: E402

r = charger_assistant(signaler="--signaler" in sys.argv).repondre(u, question)
print(f"{u.nom} (groupes : {', '.join(sorted(u.groupes))})\nQuestion : {question}\n")
print(r.texte + "\n")
for i, c in enumerate(r.citations, 1):
    print(f"  [{i}] {c.titre} : « {c.texte_cite.strip()[:160]} »\n      {c.url}")
print(f"\nPassages reçus par Claude : " + (", ".join(f"{p.espace}/{p.titre} ({n:.2f})" for p, n in r.passages) or "aucun"))
if r.refus:
    print(f"Refus : {r.raison_refus}")
if r.ticket:
    print(f"Ticket Jira « document manquant » : {r.ticket}")
print(f"Claude appelé : {'oui' if r.appel_claude else 'non'} · coût {r.cout_usd:.4f} $ · {r.duree_s:.1f} s")
