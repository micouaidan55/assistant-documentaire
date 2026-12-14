"""Le ticket « document manquant » : créé une fois, sans le nom de la personne, puis commenté."""

import json

import httpx

from assistant_doc.lacunes import ETIQUETTE, SignaleurJira, resume_ticket
from assistant_doc.modeles import Utilisateur


class FauxJira:
    def __init__(self):
        self.tickets: list[dict] = []
        self.commentaires: dict[str, int] = {}

    def __call__(self, req: httpx.Request) -> httpx.Response:
        if req.url.path == "/rest/api/3/search/jql":
            assert ETIQUETTE in req.url.params["jql"] and "!= Done" in req.url.params["jql"]
            return httpx.Response(200, json={"issues": self.tickets})
        if req.url.path == "/rest/api/3/issue":
            champs = json.loads(req.content)["fields"]
            cle = f"SCRUM-{len(self.tickets) + 1}"
            self.tickets.append({"key": cle, "fields": champs})
            return httpx.Response(201, json={"key": cle})
        if req.url.path.endswith("/comment"):
            cle = req.url.path.split("/")[-2]
            self.commentaires[cle] = self.commentaires.get(cle, 0) + 1
            return httpx.Response(201, json={})
        return httpx.Response(404)


def test_un_ticket_puis_un_commentaire_sans_doublon():
    jira = FauxJira()
    s = SignaleurJira(httpx.Client(base_url="https://x", transport=httpx.MockTransport(jira)), "SCRUM")
    paul = Utilisateur("paul", "Paul, technicien d'atelier", frozenset({"tous"}))

    cle, nouveau = s.signaler("Combien touche-t-on de prime de participation ?", paul, "note basse")
    assert (cle, nouveau) == ("SCRUM-1", True)
    champs = jira.tickets[0]["fields"]
    assert champs["labels"] == [ETIQUETTE] and champs["issuetype"] == {"name": "Tâche"}
    assert "Paul" not in json.dumps(champs, ensure_ascii=False)  # pas de nom dans le ticket

    # Même question, autrement écrite : pas de nouveau ticket, un commentaire.
    cle2, nouveau2 = s.signaler("combien touche t on de PRIME de participation", paul, "note basse")
    assert (cle2, nouveau2) == ("SCRUM-1", False) and jira.commentaires == {"SCRUM-1": 1}
    assert len(jira.tickets) == 1


def test_resume_coupe_les_questions_longues():
    assert len(resume_ticket("mot " * 100)) <= len("Document manquant : ") + 120
