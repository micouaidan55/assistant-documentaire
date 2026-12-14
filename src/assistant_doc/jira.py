"""Petits outils Jira Cloud (API REST v3) : créer un ticket, chercher, passer à « Terminé »."""

import httpx


def adf(paragraphes: list[str], puces: list[str] | None = None) -> dict:
    """Texte au format ADF (Atlassian Document Format), le format des descriptions Jira."""
    contenu = [{"type": "paragraph", "content": [{"type": "text", "text": t}]} for t in paragraphes if t]
    if puces:
        contenu.append({"type": "bulletList", "content": [
            {"type": "listItem", "content": [{"type": "paragraph", "content": [{"type": "text", "text": t}]}]}
            for t in puces]})
    return {"type": "doc", "version": 1, "content": contenu}


def _ok(r: httpx.Response) -> dict:
    if r.status_code >= 400:
        raise RuntimeError(f"Jira {r.status_code} sur {r.request.method} {r.request.url.path} : {r.text[:300]}")
    return r.json() if r.content else {}


def chercher(c: httpx.Client, jql: str, champs: str = "summary,status") -> list[dict]:
    tickets, jeton = [], None
    while True:
        params = {"jql": jql, "fields": champs, "maxResults": 100}
        if jeton:
            params["nextPageToken"] = jeton
        d = _ok(c.get("/rest/api/3/search/jql", params=params))
        tickets += d.get("issues", [])
        jeton = d.get("nextPageToken")
        if not jeton:
            return tickets


def creer(c: httpx.Client, projet: str, type_ticket: str, resume: str, description: dict,
          etiquettes: list[str], parent: str | None = None) -> str:
    champs = {"project": {"key": projet}, "issuetype": {"name": type_ticket}, "summary": resume,
              "description": description, "labels": etiquettes}
    if parent:
        champs["parent"] = {"key": parent}
    return _ok(c.post("/rest/api/3/issue", json={"fields": champs}))["key"]


def passer_a(c: httpx.Client, cle: str, categorie: str) -> bool:
    """Passe le ticket au premier statut de la catégorie voulue : « new », « indeterminate » ou « done »."""
    for t in _ok(c.get(f"/rest/api/3/issue/{cle}/transitions"))["transitions"]:
        if t["to"]["statusCategory"]["key"] == categorie:
            _ok(c.post(f"/rest/api/3/issue/{cle}/transitions", json={"transition": {"id": t["id"]}}))
            return True
    return False
