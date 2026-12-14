"""Connexion à Microsoft Graph en tant qu'application (jeton « client credentials »).

L'application est déclarée une fois dans Microsoft Entra ID (l'annuaire de l'entreprise) par
un administrateur, qui lui donne un droit de lecture : Sites.Selected (un seul site, le plus
sûr) ou Sites.Read.All (tous les sites). Le connecteur lit alors les fichiers SANS être
connecté au nom de quelqu'un : c'est pourquoi il doit relire lui-même les droits de chaque
fichier, pour ne montrer à chacun que ce qu'il peut ouvrir dans SharePoint.
"""

import os
import time

import httpx
from dotenv import load_dotenv

GRAPH = "https://graph.microsoft.com/v1.0"


class ConfigMicrosoftManquante(Exception):
    pass


class JetonGraph(httpx.Auth):
    """Demande un jeton à Entra ID et le renouvelle quelques minutes avant son expiration."""

    def __init__(self, locataire: str, client_id: str, secret: str, http: httpx.Client | None = None):
        self.url = f"https://login.microsoftonline.com/{locataire}/oauth2/v2.0/token"
        self.client_id, self.secret = client_id, secret
        self.http = http or httpx.Client(timeout=30)
        self.jeton, self.expire = "", 0.0

    def _rafraichir(self) -> None:
        r = self.http.post(self.url, data={
            "grant_type": "client_credentials", "client_id": self.client_id,
            "client_secret": self.secret, "scope": "https://graph.microsoft.com/.default"})
        r.raise_for_status()
        d = r.json()
        self.jeton, self.expire = d["access_token"], time.time() + int(d.get("expires_in", 3600)) - 300

    def auth_flow(self, requete):
        if time.time() >= self.expire:
            self._rafraichir()
        requete.headers["Authorization"] = f"Bearer {self.jeton}"
        yield requete


def client_graph() -> httpx.Client:
    load_dotenv()
    valeurs = {n: os.getenv(n, "").strip() for n in ("MS_TENANT_ID", "MS_CLIENT_ID", "MS_CLIENT_SECRET")}
    manque = [n for n, v in valeurs.items() if not v]
    if manque:
        raise ConfigMicrosoftManquante(f"Il manque dans .env : {', '.join(manque)}")
    return httpx.Client(base_url=GRAPH, timeout=60, follow_redirects=True,
                        auth=JetonGraph(*valeurs.values()))
