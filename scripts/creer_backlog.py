"""Crée dans Jira les epics et stories de demo/backlog.py, et met chacune au bon statut.

Sans risque à relancer : un ticket au même titre (étiquette assistant-doc) n'est pas recréé.
Lance : uv run python scripts/creer_backlog.py
"""

import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE), str(RACINE / "src")]

from assistant_doc.atlassian import client_atlassian  # noqa: E402
from assistant_doc.config import PROJET_JIRA  # noqa: E402
from assistant_doc.jira import adf, chercher, creer, passer_a  # noqa: E402
from demo.backlog import BACKLOG  # noqa: E402

ETIQUETTE = "assistant-doc"
CATEGORIE = {"fait": "done", "en cours": "indeterminate", "a faire": "new"}

c = client_atlassian()
existants = {t["fields"]["summary"]: t for t in
             chercher(c, f'project = "{PROJET_JIRA}" AND labels = "{ETIQUETTE}"', "summary,status")}


def assurer(resume: str, type_ticket: str, description: dict, statut: str, parent: str | None = None) -> str:
    if resume in existants:
        cle = existants[resume]["key"]
        actuel = existants[resume]["fields"]["status"]["statusCategory"]["key"]
    else:
        cle, actuel = creer(c, PROJET_JIRA, type_ticket, resume, description, [ETIQUETTE], parent), "new"
        print(f"  {cle} créé : {resume}")
    if actuel != CATEGORIE[statut]:
        passer_a(c, cle, CATEGORIE[statut])
    return cle


for epic, stories in BACKLOG:
    statuts = {s[1] for s in stories}
    statut_epic = "fait" if statuts == {"fait"} else "a faire" if statuts == {"a faire"} else "en cours"
    cle_epic = assurer(epic, "Epic", adf([f"Thème du projet assistant documentaire : {epic}."]), statut_epic)
    print(f"{cle_epic} [{statut_epic}] {epic}")
    for resume, statut, histoire, criteres in stories:
        cle = assurer(resume, "Story", adf([histoire, "Critères d'acceptation :"], criteres), statut, cle_epic)
        print(f"   {cle} [{statut}] {resume}")
