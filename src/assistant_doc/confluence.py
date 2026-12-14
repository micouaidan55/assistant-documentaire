"""Lecture des pages Confluence Cloud (API REST v2), avec leurs métadonnées et leurs droits."""

from collections.abc import Iterator

import httpx

from .droits import (
    acces_depuis_fichier,
    acces_depuis_permissions_espace,
    verrou_restriction_page,
)
from .modeles import Acces, Document


class ConnecteurConfluence:
    """mode_droits = "fichier" (offre gratuite, config/droits.yaml) ou "confluence" (vrais droits)."""

    def __init__(self, client: httpx.Client, espaces: list[str], mode_droits: str = "fichier",
                 config_droits: dict | None = None):
        if mode_droits not in ("fichier", "confluence"):
            raise ValueError(f"mode_droits inconnu : {mode_droits}")
        self.c = client
        self.espaces = espaces
        self.mode_droits = mode_droits
        self.config_droits = config_droits or {}
        self._noms_groupes: dict[str, str] = {}
        self._restrictions: dict[str, frozenset[str] | None] = {}
        self._auteurs: dict[str, str] = {}

    # --- appels à l'API -------------------------------------------------

    def _get(self, chemin: str, params: dict | None = None) -> dict:
        r = self.c.get(chemin, params=params)
        r.raise_for_status()
        return r.json()

    def _tout(self, chemin: str, params: dict | None = None) -> Iterator[dict]:
        """Parcourt toutes les pages de résultats (l'API en rend 250 au plus à la fois)."""
        donnees = self._get(chemin, params)
        while True:
            yield from donnees.get("results", [])
            suivant = donnees.get("_links", {}).get("next")
            if not suivant:
                return
            donnees = self._get(suivant)

    # --- droits ---------------------------------------------------------

    def _nom_groupe(self, id_groupe: str) -> str:
        if id_groupe not in self._noms_groupes:
            g = self._get("/wiki/rest/api/group/by-id", {"id": id_groupe})
            self._noms_groupes[id_groupe] = g["name"]
        return self._noms_groupes[id_groupe]

    def _acces_espace(self, espace: dict) -> Acces:
        if self.mode_droits == "fichier":
            return acces_depuis_fichier(espace["key"], self.config_droits)
        perms = self._tout(f"/wiki/api/v2/spaces/{espace['id']}/permissions", {"limit": 250})
        return acces_depuis_permissions_espace(perms, self._nom_groupe)

    def _restriction(self, id_page: str) -> frozenset[str] | None:
        if id_page not in self._restrictions:
            r = self._get(f"/wiki/rest/api/content/{id_page}/restriction/byOperation/read")
            self._restrictions[id_page] = verrou_restriction_page(r)
        return self._restrictions[id_page]

    def _acces_page(self, page: dict, acces_espace: Acces) -> Acces:
        """Droits de l'espace + restriction de la page + restrictions héritées de ses pages parentes."""
        if self.mode_droits == "fichier":
            return list(acces_espace)
        acces = list(acces_espace)
        ancetres = [a["id"] for a in self._tout(f"/wiki/api/v2/pages/{page['id']}/ancestors")]
        for id_page in [*ancetres, page["id"]]:
            verrou = self._restriction(id_page)
            if verrou is not None:
                acces.append(verrou)
        return acces

    # --- pages ----------------------------------------------------------

    def _auteur(self, id_compte: str | None) -> str:
        if not id_compte:
            return ""
        if id_compte not in self._auteurs:
            r = self.c.get("/wiki/rest/api/user", params={"accountId": id_compte})
            self._auteurs[id_compte] = r.json().get("displayName", "") if r.status_code == 200 else ""
        return self._auteurs[id_compte]

    def etat(self) -> dict[str, tuple[int, Acces]]:
        """Version et droits actuels de chaque page, sans télécharger les contenus.

        Sert à la synchro : une page dont la version a changé est retéléchargée ;
        les droits, eux, sont relus à chaque fois, car changer les droits d'un
        espace ne change pas la version des pages.
        """
        res = {}
        for espace in self._lister_espaces():
            acces_espace = self._acces_espace(espace)
            for p in self._tout(f"/wiki/api/v2/spaces/{espace['id']}/pages", {"limit": 250}):
                res[p["id"]] = (p["version"]["number"], self._acces_page(p, acces_espace))
        return res

    def _lister_espaces(self) -> list[dict]:
        return list(self._tout("/wiki/api/v2/spaces", {"keys": ",".join(self.espaces), "limit": 250}))

    def documents(self, seulement: set[str] | None = None) -> Iterator[Document]:
        """Toutes les pages des espaces suivis ; seulement = identifiants à télécharger."""
        for espace in self._lister_espaces():
            acces_espace = self._acces_espace(espace)
            pages = self._tout(f"/wiki/api/v2/spaces/{espace['id']}/pages",
                               {"limit": 250, "body-format": "storage"})
            for p in pages:
                if seulement is not None and p["id"] not in seulement:
                    continue
                etiquettes = [e["name"] for e in self._tout(f"/wiki/api/v2/pages/{p['id']}/labels")]
                yield Document(
                    source="confluence",
                    id=p["id"],
                    titre=p["title"],
                    contenu_html=p.get("body", {}).get("storage", {}).get("value", ""),
                    url=str(self.c.base_url).rstrip("/") + "/wiki" + p.get("_links", {}).get("webui", ""),
                    espace=espace["key"],
                    version=p["version"]["number"],
                    modifie_le=p["version"].get("createdAt", ""),
                    auteur=self._auteur(p["version"].get("authorId")),
                    etiquettes=etiquettes,
                    acces=self._acces_page(p, acces_espace),
                )
