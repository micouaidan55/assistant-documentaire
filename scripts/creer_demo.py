"""Crée dans Confluence les espaces et pages inventés de demo/contenu.py.

Sans risque à relancer : un espace ou une page qui existe déjà n'est pas recréé.
Lance : uv run python scripts/creer_demo.py
"""

import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE), str(RACINE / "src")]

from assistant_doc.atlassian import client_atlassian  # noqa: E402
from demo.contenu import ESPACES  # noqa: E402

c = client_atlassian()


def verifier(r):
    if r.status_code >= 400:
        sys.exit(f"Erreur {r.status_code} sur {r.request.method} {r.request.url.path} : {r.text[:400]}")
    return r.json()


def espace(e: dict) -> dict:
    trouves = verifier(c.get("/wiki/api/v2/spaces", params={"keys": e["cle"]}))["results"]
    if trouves:
        print(f"Espace {e['cle']} : existe déjà")
        return trouves[0]
    verifier(c.post("/wiki/rest/api/space", json={
        "key": e["cle"],
        "name": e["nom"],
        "description": {"plain": {"value": e["description"], "representation": "plain"}},
    }))
    print(f"Espace {e['cle']} : créé")
    return verifier(c.get("/wiki/api/v2/spaces", params={"keys": e["cle"]}))["results"][0]


PIECES = RACINE / "demo" / "pieces_jointes"


def joindre(id_page: str, nom: str) -> None:
    deja = verifier(c.get(f"/wiki/api/v2/pages/{id_page}/attachments", params={"filename": nom}))["results"]
    if deja:
        print(f"      pièce jointe {nom} : existe déjà")
        return
    with open(PIECES / nom, "rb") as f:
        verifier(c.post(f"/wiki/rest/api/content/{id_page}/child/attachment",
                        headers={"X-Atlassian-Token": "no-check"},
                        files={"file": (nom, f, "application/pdf")}))
    print(f"      pièce jointe {nom} : ajoutée")


def page(id_espace: str, p: dict) -> None:
    existe = verifier(c.get("/wiki/api/v2/pages", params={"space-id": id_espace, "title": p["titre"]}))["results"]
    if existe:
        print(f"   page « {p['titre']} » : existe déjà")
        for nom in p.get("pieces_jointes", []):
            joindre(existe[0]["id"], nom)
        return
    cree = verifier(c.post("/wiki/api/v2/pages", json={
        "spaceId": id_espace,
        "status": "current",
        "title": p["titre"],
        "body": {"representation": "storage", "value": p["corps"].strip()},
    }))
    verifier(c.post(f"/wiki/rest/api/content/{cree['id']}/label",
                    json=[{"prefix": "global", "name": n} for n in p["etiquettes"]]))
    print(f"   page « {p['titre']} » : créée")
    for nom in p.get("pieces_jointes", []):
        joindre(cree["id"], nom)


for e in ESPACES:
    s = espace(e)
    for p in e["pages"]:
        page(s["id"], p)
