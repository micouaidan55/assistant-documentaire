"""Lecture d'une bibliothèque de documents SharePoint (ou d'un OneDrive) par Microsoft Graph.

Vocabulaire :
- un SITE SharePoint est l'espace d'une équipe ou d'un service (≈ un espace Confluence) ;
- une BIBLIOTHÈQUE de documents est un dossier partagé du site (« Documents » par défaut) ;
  Graph l'appelle un « drive », et chaque fichier ou dossier un « driveItem ».

Synchronisation : Graph fournit une « requête delta ». Le premier appel renvoie tout, avec à la
fin un lien delta ; on le garde, et l'appel suivant ne renvoie que ce qui a changé depuis
(fichiers ajoutés, modifiés, supprimés). C'est plus efficace que la comparaison de versions de
Confluence, où il faut relister toutes les pages.

Droits : dans SharePoint, un fichier hérite des droits de sa bibliothèque, mais on peut le
partager en plus (à une personne, à un groupe, ou par un lien « toute l'organisation »).
On lit donc les droits de CHAQUE fichier (GET .../permissions), à chaque synchro, car un
changement de partage ne change pas toujours le contenu du fichier.
"""

import json
from collections.abc import Iterator
from pathlib import Path

import httpx

from .droits import TOUS
from .extraction import extraire_fichier, pris_en_charge, resume_methode
from .modeles import Acces, Document

ROLES_LECTURE = {"read", "write", "owner", "sp.full control", "sp.edit"}


def cles_depuis_permissions(permissions: list[dict], correspondance: dict[str, str]) -> Acces:
    """Droits d'un fichier → un verrou : il suffit d'avoir l'une des clés pour le lire.

    correspondance : nom d'un groupe Microsoft (Entra ID ou groupe SharePoint) → nom de groupe
    de l'assistant (« Équipe RH » → « rh »). Un groupe absent de la correspondance garde son nom
    Microsoft, précédé de « ms: » : personne ne l'a dans l'assistant tant qu'on ne l'a pas relié,
    ce qui revient à refuser par défaut.
    """
    cles: set[str] = set()
    for p in permissions:
        if not ROLES_LECTURE & {r.lower() for r in p.get("roles", [])}:
            continue
        lien = p.get("link") or {}
        if lien.get("scope") in ("organization", "anonymous"):
            cles.add(TOUS)  # lien « toute l'organisation » (un lien anonyme est encore plus ouvert)
        beneficiaires = [p.get("grantedToV2") or {}] + list(p.get("grantedToIdentitiesV2") or [])
        for b in beneficiaires:
            for genre in ("group", "siteGroup"):
                if genre in b:
                    nom = b[genre].get("displayName", "")
                    cles.add(correspondance.get(nom, f"ms:{nom}"))
            if "user" in b:
                ident = b["user"].get("email") or b["user"].get("id")
                if ident:
                    cles.add(f"user:{ident}")
    return [frozenset(cles)] if cles else []


class ConnecteurSharePoint:
    source = "sharepoint"

    def __init__(self, client: httpx.Client, id_drive: str, nom_espace: str,
                 correspondance: dict[str, str], chemin_etat: Path | None = None):
        self.c, self.id_drive, self.nom_espace = client, id_drive, nom_espace
        self.correspondance = correspondance
        self.chemin_etat = chemin_etat
        # État gardé entre deux synchros : le lien delta et les fichiers connus.
        self.lien_delta: str | None = None
        self.fichiers: dict[str, dict] = {}
        if chemin_etat and chemin_etat.exists():
            d = json.loads(chemin_etat.read_text())
            self.lien_delta, self.fichiers = d.get("lien_delta"), d.get("fichiers", {})

    def _get(self, url: str, params: dict | None = None) -> dict:
        r = self.c.get(url, params=params)
        r.raise_for_status()
        return r.json()

    def _changements(self) -> Iterator[dict]:
        """Éléments changés depuis le dernier lien delta (tous, la première fois)."""
        url = self.lien_delta or f"/drives/{self.id_drive}/root/delta"
        while True:
            d = self._get(url)
            yield from d.get("value", [])
            if "@odata.nextLink" in d:
                url = d["@odata.nextLink"]
                continue
            self.lien_delta = d.get("@odata.deltaLink")
            return

    def _acces(self, id_fichier: str) -> Acces:
        perms = self._get(f"/drives/{self.id_drive}/items/{id_fichier}/permissions").get("value", [])
        return cles_depuis_permissions(perms, self.correspondance)

    def etat(self) -> dict[str, tuple[str, Acces]]:
        for e in self._changements():
            if "deleted" in e:
                self.fichiers.pop(e["id"], None)
                continue
            mime = (e.get("file") or {}).get("mimeType")
            if "file" not in e or not pris_en_charge(mime):
                continue  # dossiers et types non lus (images, vidéos…)
            self.fichiers[e["id"]] = {
                "nom": e.get("name", ""),
                "mime": mime,
                # cTag change quand le CONTENU change (eTag change aussi pour un simple renommage).
                "version": e.get("cTag") or e.get("eTag") or e.get("lastModifiedDateTime", ""),
                "modifie_le": e.get("lastModifiedDateTime", ""),
                "auteur": ((e.get("lastModifiedBy") or {}).get("user") or {}).get("displayName", ""),
                "url": e.get("webUrl", ""),
                "dossier": (e.get("parentReference") or {}).get("path", "").split("root:")[-1],
            }
        self._enregistrer()
        return {i: (f["version"], self._acces(i)) for i, f in self.fichiers.items()}

    def documents(self, seulement: set[str] | None = None) -> Iterator[Document]:
        for id_fichier, f in self.fichiers.items():
            if seulement is not None and id_fichier not in seulement:
                continue
            r = self.c.get(f"/drives/{self.id_drive}/items/{id_fichier}/content")
            r.raise_for_status()
            pages = extraire_fichier(f["mime"], r.content)
            methode, confiance = resume_methode(pages)
            yield Document(
                source="sharepoint",
                id=id_fichier,
                titre=f"{f['dossier'].strip('/') + ' › ' if f['dossier'].strip('/') else ''}{f['nom']}",
                contenu_html="",
                url=f["url"],
                espace=self.nom_espace,
                version=f["version"],
                modifie_le=f["modifie_le"],
                auteur=f["auteur"],
                etiquettes=[],
                acces=self._acces(id_fichier),
                texte="\n".join(p.texte for p in pages),
                extraction=methode,
                confiance_ocr=confiance,
            )

    def _enregistrer(self) -> None:
        if self.chemin_etat:
            self.chemin_etat.parent.mkdir(parents=True, exist_ok=True)
            self.chemin_etat.write_text(json.dumps(
                {"lien_delta": self.lien_delta, "fichiers": self.fichiers}, ensure_ascii=False, indent=1))


def trouver_bibliotheque(c: httpx.Client, hote: str, chemin_site: str, nom: str) -> str:
    """Identifiant (« drive id ») de la bibliothèque `nom` du site https://<hote>/<chemin_site>."""
    site = c.get(f"/sites/{hote}:/{chemin_site.strip('/')}")
    site.raise_for_status()
    drives = c.get(f"/sites/{site.json()['id']}/drives")
    drives.raise_for_status()
    for d in drives.json().get("value", []):
        if d.get("name") == nom:
            return d["id"]
    noms = ", ".join(d.get("name", "?") for d in drives.json().get("value", []))
    raise LookupError(f"Bibliothèque « {nom} » introuvable sur ce site (bibliothèques : {noms}).")
