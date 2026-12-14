"""Importe les réponses d'un formulaire (fichier CSV) : un ticket Jira « Demande » à valider par réponse.

Lance : uv run python scripts/importer_demandes.py demo/reponses_formulaire.csv
        uv run python scripts/importer_demandes.py demo/reponses_formulaire.csv --essai   (brouillons seulement, aucun ticket)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import anthropic  # noqa: E402

from assistant_doc.atlassian import client_atlassian  # noqa: E402
from assistant_doc.config import PROJET_JIRA  # noqa: E402
from assistant_doc.demandes import backlog_ouvert, deposer, lire_csv, preparer  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
if len(args) != 1:
    sys.exit("Usage : importer_demandes.py <fichier.csv> [--essai]")
essai = "--essai" in sys.argv
jira, claude = client_atlassian(), anthropic.Anthropic()
site = str(jira.base_url).rstrip("/")

for d in lire_csv(Path(args[0])):
    b = preparer(d, backlog_ouvert(jira, PROJET_JIRA), claude)  # backlog relu à chaque fois : les doublons
    cle = "(essai, pas de ticket)" if essai else deposer(jira, PROJET_JIRA, d, b)  # entre réponses sont vus
    print(f"\n[{d.equipe}] {b.resume}\n  → {cle}" + ("" if essai else f"  {site}/browse/{cle}"))
    print(f"  Story : en tant que {b.story.en_tant_que}, je veux {b.story.je_veux}, pour {b.story.pour}.")
    print(f"  Priorité suggérée : {b.priorite}" + (f" · doublon probable de {b.doublon_de}" if b.doublon_de else "")
          + (f"\n  Alerte : {b.alerte}" if b.alerte else ""))
