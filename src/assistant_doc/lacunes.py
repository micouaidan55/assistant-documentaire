"""Quand l'assistant ne trouve pas la réponse, il peut ouvrir un ticket « document manquant » dans Jira.

Les responsables des documents voient ainsi ce que les salariés cherchent sans
le trouver : c'est la liste des pages à écrire. Deux précautions :
- le ticket ne dit pas qui a posé la question, seulement ses groupes ;
- une même question déjà signalée (ticket encore ouvert) n'ouvre pas de doublon,
  elle ajoute un commentaire « demandé à nouveau ».
"""

import re
import unicodedata
from datetime import date

from .jira import adf, chercher, creer
from .modeles import Utilisateur

ETIQUETTE = "lacune-documentaire"


def _normaliser(question: str) -> str:
    t = unicodedata.normalize("NFD", question.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return " ".join(re.findall(r"[a-z0-9]+", t))  # la ponctuation compte comme un espace


def resume_ticket(question: str) -> str:
    q = re.sub(r"\s+", " ", question).strip()
    return "Document manquant : " + (q if len(q) <= 120 else q[:117] + "…")


class SignaleurJira:
    def __init__(self, client, projet: str):
        self.c, self.projet = client, projet

    def signaler(self, question: str, utilisateur: Utilisateur, raison: str) -> tuple[str, bool]:
        """Renvoie (clé du ticket, nouveau ?)."""
        cible = _normaliser(question)
        ouverts = chercher(self.c, f'project = "{self.projet}" AND labels = "{ETIQUETTE}" '
                                   f'AND statusCategory != Done')
        for t in ouverts:
            if _normaliser(t["fields"]["summary"].removeprefix("Document manquant : ")) == cible:
                self.c.post(f"/rest/api/3/issue/{t['key']}/comment", json={"body": adf(
                    [f"Demandé à nouveau le {date.today():%d/%m/%Y} par une personne des groupes : "
                     f"{', '.join(sorted(utilisateur.groupes))}."])}).raise_for_status()
                return t["key"], False
        description = adf(
            [f"L'assistant documentaire n'a pas trouvé de réponse le {date.today():%d/%m/%Y}.",
             f"Question posée : « {question.strip()} »",
             f"Groupes de la personne : {', '.join(sorted(utilisateur.groupes))} "
             "(son nom n'est pas enregistré).",
             f"Raison technique : {raison}",
             "À faire : vérifier si un document répond déjà (dans un espace que ces groupes ne voient pas), "
             "sinon l'écrire ou le compléter."])
        return creer(self.c, self.projet, "Tâche", resume_ticket(question), description, [ETIQUETTE]), True
