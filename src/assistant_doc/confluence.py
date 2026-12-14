"""Lecture des pages Confluence Cloud (API REST v2), avec leurs métadonnées et leurs droits."""

from collections.abc import Iterator

import httpx

from .droits import (
    acces_depuis_fichier,
    acces_depuis_permissions_espace,
    verrou_restriction_page,
)
from .extraction import extraire_pdf, resume_methode
from .modeles import Acces, Document

TYPES_LUS = {"application/pdf"}  # pièces jointes lues ; les autres (images, tableurs…) sont ignorées


class ConnecteurConfluence:
    """mode_droits = "fichier" (offre gratuite, config/droits.yaml) ou "confluence" (vrais droits)."""

    source = "confluence"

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
                acces = self._acces_page(p, acces_espace)
                res[p["id"]] = (p["version"]["number"], acces)
                # Une pièce jointe a les droits de sa page : qui ne voit pas la page ne voit pas le PDF.
                for a in self._pieces_jointes(p["id"]):
                    res[a["id"]] = (a["version"]["number"], acces)
        return res

    def _pieces_jointes(self, id_page: str) -> list[dict]:
        return [a for a in self._tout(f"/wiki/api/v2/pages/{id_page}/attachments", {"limit": 250})
                if a.get("mediaType") in TYPES_LUS]

    def _document_piece_jointe(self, a: dict, page: Document) -> Document:
        r = self.c.get("/wiki" + a["downloadLink"], follow_redirects=True)
        r.raise_for_status()
        pages = extraire_pdf(r.content)
        methode, confiance = resume_methode(pages)
        texte = "\n".join(p.texte for p in pages) if len(pages) == 1 else \
            "\n".join(f"[page {p.numero}]\n{p.texte}" for p in pages)
        return Document(
            source="confluence",
            id=a["id"],
            titre=f"{page.titre} › {a['title']}",
            contenu_html="",
            url=str(self.c.base_url).rstrip("/") + "/wiki" + a.get("_links", {}).get("webui", ""),
            espace=page.espace,
            version=a["version"]["number"],
            modifie_le=a["version"].get("createdAt", ""),
            auteur=self._auteur(a["version"].get("authorId")),
            etiquettes=list(page.etiquettes),
            acces=list(page.acces),
            texte=texte,
            extraction=methode,
            confiance_ocr=confiance,
            page_parente=page.id,
        )

    def _lister_espaces(self) -> list[dict]:
        return list(self._tout("/wiki/api/v2/spaces", {"keys": ",".join(self.espaces), "limit": 250}))

    def documents(self, seulement: set[str] | None = None) -> Iterator[Document]:
        """Toutes les pages des espaces suivis ; seulement = identifiants à télécharger."""
        for espace in self._lister_espaces():
            acces_espace = self._acces_espace(espace)
            pages = self._tout(f"/wiki/api/v2/spaces/{espace['id']}/pages",
                               {"limit": 250, "body-format": "storage"})
            for p in pages:
                pieces = [a for a in self._pieces_jointes(p["id"]) if seulement is None or a["id"] in seulement]
                if seulement is not None and p["id"] not in seulement and not pieces:
                    continue
                doc = self._document_page(p, espace, acces_espace)
                if seulement is None or p["id"] in seulement:
                    yield doc
                for a in pieces:
                    yield self._document_piece_jointe(a, doc)

    def _document_page(self, p: dict, espace: dict, acces_espace: Acces) -> Document:
        etiquettes = [e["name"] for e in self._tout(f"/wiki/api/v2/pages/{p['id']}/labels")]
        return Document(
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
