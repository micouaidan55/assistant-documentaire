"""Vérifie que le jeton Atlassian marche, sans jamais l'afficher.

Lance : uv run python scripts/verifier_connexion.py
"""

import os
import sys

import httpx
from dotenv import load_dotenv

load_dotenv()

site = os.getenv("ATLASSIAN_SITE", "").rstrip("/")
email = os.getenv("ATLASSIAN_EMAIL", "").strip()
jeton = os.getenv("ATLASSIAN_API_TOKEN", "").strip()

manque = [nom for nom, val in [("ATLASSIAN_EMAIL", email), ("ATLASSIAN_API_TOKEN", jeton)] if not val]
if manque:
    sys.exit(f"Il manque dans le fichier .env : {', '.join(manque)}")

client = httpx.Client(base_url=site, auth=(email, jeton), timeout=20, headers={"Accept": "application/json"})


def appeler(chemin: str, params: dict | None = None) -> dict | list | None:
    r = client.get(chemin, params=params)
    if r.status_code == 401:
        sys.exit("Refusé (401) : l'adresse mail ou le jeton ne correspond pas.")
    if r.status_code >= 400:
        print(f"  {chemin} → erreur {r.status_code}")
        return None
    return r.json()


moi = appeler("/rest/api/3/myself")
print(f"Connecté en tant que : {moi['displayName']}\n")

print("Espaces Confluence :")
espaces = appeler("/wiki/api/v2/spaces", {"limit": 50})
for e in (espaces or {}).get("results", []):
    pages = appeler("/wiki/api/v2/pages", {"space-id": e["id"], "limit": 250}) or {}
    print(f"  - {e['name']} (clé {e['key']}, type {e['type']}) : {len(pages.get('results', []))} page(s)")

print("\nProjets Jira :")
for p in appeler("/rest/api/3/project") or []:
    print(f"  - {p['name']} (clé {p['key']})")
