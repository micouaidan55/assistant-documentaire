"""Connecteur SharePoint sur des réponses Microsoft Graph simulées (formes de l'API v1.0)."""

import io
from pathlib import Path

import httpx
from docx import Document as DocumentWord

from assistant_doc.droits import peut_lire
from assistant_doc.index import Index
from assistant_doc.ingestion import decouper
from assistant_doc.microsoft import JetonGraph
from assistant_doc.modeles import Document, Utilisateur
from assistant_doc.sharepoint import ConnecteurSharePoint, cles_depuis_permissions
from assistant_doc.synchro import synchroniser

PDF = (Path(__file__).resolve().parents[1] / "demo" / "pieces_jointes" / "charte-informatique.pdf").read_bytes()
MIME_DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
CORRESPONDANCE = {"Équipe RH": "rh", "Comité de direction": "direction"}

PAUL = Utilisateur("paul", "Paul", frozenset({"tous"}))
CAMILLE = Utilisateur("camille", "Camille", frozenset({"tous", "rh"}))


def docx(*lignes: str) -> bytes:
    d = DocumentWord()
    d.add_heading("Mutuelle d'entreprise", level=1)
    for l in lignes:
        d.add_paragraph(l)
    t = d.add_table(rows=2, cols=2)
    t.cell(0, 0).text, t.cell(0, 1).text = "Garantie", "Remboursement"
    t.cell(1, 0).text, t.cell(1, 1).text = "Optique", "150 euros par an"
    sortie = io.BytesIO()
    d.save(sortie)
    return sortie.getvalue()


def element(id_, nom, mime, ctag, dossier="/drive/root:"):
    return {"id": id_, "name": nom, "file": {"mimeType": mime}, "cTag": ctag, "eTag": ctag + "e",
            "lastModifiedDateTime": "2026-12-14T10:00:00Z", "webUrl": f"https://x.sharepoint.com/{nom}",
            "lastModifiedBy": {"user": {"displayName": "Camille"}}, "parentReference": {"path": dossier}}


class FauxGraph:
    def __init__(self):
        self.contenus = {"pdf1": PDF, "doc1": docx("La mutuelle est prise en charge à 60 %.")}
        self.deltas = {
            None: {"value": [
                {"id": "dossier", "name": "RH", "folder": {"childCount": 1}},
                element("pdf1", "charte.pdf", "application/pdf", "c1"),
            ], "@odata.nextLink": "https://graph.microsoft.com/v1.0/drives/D/root/delta?page=2"},
            "page2": {"value": [
                element("doc1", "mutuelle.docx", MIME_DOCX, "c1", "/drive/root:/RH"),
                element("img1", "photo.png", "image/png", "c1"),
            ], "@odata.deltaLink": "https://graph.microsoft.com/v1.0/drives/D/root/delta?token=1"},
            "token1": {"value": [], "@odata.deltaLink": "https://graph.microsoft.com/v1.0/drives/D/root/delta?token=2"},
        }
        self.permissions = {
            "pdf1": [{"roles": ["read"], "link": {"scope": "organization", "type": "view"}}],
            "doc1": [{"roles": ["read"], "grantedToV2": {"group": {"displayName": "Équipe RH"}}},
                     {"roles": ["owner"], "grantedToV2": {"user": {"displayName": "Camille", "email": "c@x"}}}],
        }
        self.telecharges: list[str] = []

    def __call__(self, req: httpx.Request) -> httpx.Response:
        chemin, params = req.url.path, req.url.params
        if chemin.endswith("/root/delta"):
            cle = "page2" if params.get("page") == "2" else f"token{params['token']}" if "token" in params else None
            return httpx.Response(200, json=self.deltas[cle])
        if chemin.endswith("/permissions"):
            return httpx.Response(200, json={"value": self.permissions[chemin.split("/")[-2]]})
        if chemin.endswith("/content"):
            ident = chemin.split("/")[-2]
            self.telecharges.append(ident)
            return httpx.Response(200, content=self.contenus[ident])
        return httpx.Response(404)


def connecteur(graph, tmp_path) -> ConnecteurSharePoint:
    client = httpx.Client(base_url="https://graph.microsoft.com/v1.0", transport=httpx.MockTransport(graph))
    return ConnecteurSharePoint(client, "D", "SharePoint RH", CORRESPONDANCE, tmp_path / "etat_sp.json")


def test_premiere_synchro_puis_delta(tmp_path):
    graph, index = FauxGraph(), Index(tmp_path / "index.json")
    # Un document Confluence déjà indexé : la synchro SharePoint ne doit pas y toucher.
    page = Document("confluence", "123", "Télétravail", "<p>Deux jours</p>", "", "TOUS", 1, "", "", [],
                    [frozenset({"tous"})])
    index.ajouter("123", 1, decouper(page), "confluence")

    r = synchroniser(connecteur(graph, tmp_path), index)
    assert sorted(r.ajoutes) == ["doc1", "pdf1"]  # dossier et image ignorés
    assert index.sources == {"123": "confluence", "pdf1": "sharepoint", "doc1": "sharepoint"}
    mutuelle = [p for p in index.passages.values() if p.document_id == "doc1"]
    assert "Optique | 150 euros par an" in mutuelle[0].texte and mutuelle[0].titre == "RH › mutuelle.docx"
    assert mutuelle[0].acces == [frozenset({"rh", "user:c@x"})]

    # Deuxième synchro, nouvel objet (comme un nouveau lancement) : le lien delta est relu du disque.
    graph.telecharges.clear()
    graph.deltas["token1"] = {"value": [
        element("doc1", "mutuelle.docx", MIME_DOCX, "c2", "/drive/root:/RH"),
        {"id": "pdf1", "deleted": {"state": "deleted"}},
    ], "@odata.deltaLink": "https://graph.microsoft.com/v1.0/drives/D/root/delta?token=2"}
    graph.contenus["doc1"] = docx("La mutuelle est prise en charge à 70 %.")
    r = synchroniser(connecteur(graph, tmp_path), index)
    assert (r.modifies, r.supprimes, r.ajoutes) == (["doc1"], ["pdf1"], [])
    assert graph.telecharges == ["doc1"]
    assert "70 %" in " ".join(p.texte for p in index.passages.values() if p.document_id == "doc1")
    assert "123" in index.versions  # le document Confluence est toujours là


def test_partage_retire_sans_changement_de_contenu(tmp_path):
    graph, index = FauxGraph(), Index()
    synchroniser(connecteur(graph, tmp_path), index)
    graph.permissions["pdf1"] = [{"roles": ["read"], "grantedToV2": {"group": {"displayName": "Comité de direction"}}}]
    r = synchroniser(connecteur(graph, tmp_path), index)
    assert r.droits_changes == ["pdf1"]
    charte = next(p for p in index.passages.values() if p.document_id == "pdf1")
    assert not peut_lire(PAUL, charte.acces)


def test_traduction_des_droits_microsoft():
    perms = [
        {"roles": ["read"], "grantedToV2": {"siteGroup": {"displayName": "Équipe RH"}}},
        {"roles": ["read"], "grantedToV2": {"group": {"displayName": "Groupe inconnu"}}},
        {"roles": ["read"], "link": {"scope": "users", "type": "view"},
         "grantedToIdentitiesV2": [{"user": {"id": "u-42"}}]},
        {"roles": ["restricted view"], "grantedToV2": {"group": {"displayName": "Comité de direction"}}},
    ]
    acces = cles_depuis_permissions(perms, CORRESPONDANCE)
    assert acces == [frozenset({"rh", "ms:Groupe inconnu", "user:u-42"})]  # « restricted view » ignoré
    assert peut_lire(CAMILLE, acces) and not peut_lire(PAUL, acces)
    assert cles_depuis_permissions([], CORRESPONDANCE) == []  # aucun droit connu : personne


def test_jeton_demande_une_fois_et_ajoute():
    appels = []

    def entra(req):
        appels.append(req.url.path)
        return httpx.Response(200, json={"access_token": "abc", "expires_in": 3600})

    auth = JetonGraph("locataire", "id", "secret", httpx.Client(transport=httpx.MockTransport(entra)))
    vus = []
    graph = httpx.Client(auth=auth, transport=httpx.MockTransport(
        lambda r: vus.append(r.headers["Authorization"]) or httpx.Response(200, json={})))
    graph.get("https://graph.microsoft.com/v1.0/me")
    graph.get("https://graph.microsoft.com/v1.0/me")
    assert appels == ["/locataire/oauth2/v2.0/token"] and vus == ["Bearer abc", "Bearer abc"]
