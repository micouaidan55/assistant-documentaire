"""La synchro ne retélécharge que ce qui a changé, retire ce qui a disparu, et suit les droits."""

from pathlib import Path

import httpx

from assistant_doc.confluence import ConnecteurConfluence
from assistant_doc.index import Index
from assistant_doc.modeles import Document
from assistant_doc.synchro import synchroniser

PDF_TEXTE = Path(__file__).resolve().parents[1] / "demo" / "pieces_jointes" / "charte-informatique.pdf"
TOUS, RH = [frozenset({"tous"})], [frozenset({"rh"})]


class SourceFactice:
    def __init__(self):
        self.pages: dict[str, tuple[int, list, str]] = {}  # id → (version, droits, html)
        self.telecharges: list[str] = []

    def etat(self):
        return {i: (v, a) for i, (v, a, _) in self.pages.items()}

    def documents(self, seulement=None):
        for i, (v, a, html) in self.pages.items():
            if seulement is None or i in seulement:
                self.telecharges.append(i)
                yield Document("confluence", i, f"Page {i}", html, "", "TOUS", v, "", "", [], a)


def test_cycle_complet(tmp_path):
    src, index = SourceFactice(), Index(tmp_path / "index.json")
    src.pages = {"1": (1, TOUS, "<p>Télétravail deux jours</p>"), "2": (1, TOUS, "<p>Notes de frais</p>")}

    r = synchroniser(src, index)
    assert sorted(r.ajoutes) == ["1", "2"] and len(index.passages) == 2

    # Rien n'a changé : rien n'est retéléchargé.
    src.telecharges.clear()
    r = synchroniser(src, index)
    assert src.telecharges == [] and r.inchanges == 2

    # Page 1 modifiée, page 2 supprimée, page 3 créée.
    src.pages["1"] = (2, TOUS, "<p>Télétravail trois jours</p>")
    del src.pages["2"]
    src.pages["3"] = (1, TOUS, "<p>Accueil</p>")
    src.telecharges.clear()
    r = synchroniser(src, index)
    assert (r.modifies, r.supprimes, r.ajoutes) == (["1"], ["2"], ["3"])
    assert sorted(src.telecharges) == ["1", "3"]
    assert "trois jours" in index.passages["confluence:1:0"].texte
    assert not any(p.document_id == "2" for p in index.passages.values())

    # Les droits de l'espace changent sans nouvelle version : ils sont quand même suivis.
    src.pages["1"] = (2, RH, src.pages["1"][2])
    r = synchroniser(src, index)
    assert r.droits_changes == ["1"] and index.passages["confluence:1:0"].acces == RH

    # L'index se relit tel quel depuis le disque.
    relu = Index(tmp_path / "index.json")
    assert relu.versions == {"1": 2, "3": 1}
    assert relu.passages["confluence:1:0"].acces == RH


def _transport(pages_espace: list[dict], pieces: dict | None = None, telecharges: list | None = None):
    """Faux Confluence : un espace, des pages sur deux pages de résultats, une restriction héritée."""

    def repondre(req: httpx.Request) -> httpx.Response:
        chemin = req.url.path
        if chemin == "/wiki/api/v2/spaces":
            return httpx.Response(200, json={"results": [{"id": "10", "key": "RH"}]})
        if chemin == "/wiki/api/v2/spaces/10/permissions":
            return httpx.Response(200, json={"results": [
                {"principal": {"type": "group", "id": "g1"}, "operation": {"key": "read", "targetType": "space"}}]})
        if chemin == "/wiki/rest/api/group/by-id":
            return httpx.Response(200, json={"name": "rh"})
        if chemin == "/wiki/api/v2/spaces/10/pages":
            if req.url.params.get("cursor") == "2":
                return httpx.Response(200, json={"results": pages_espace[1:]})
            return httpx.Response(200, json={"results": pages_espace[:1],
                                             "_links": {"next": "/wiki/api/v2/spaces/10/pages?cursor=2"}})
        if chemin.endswith("/ancestors"):
            return httpx.Response(200, json={"results": [{"id": "100"}] if "/101/" in chemin else []})
        if chemin.endswith("/restriction/byOperation/read"):
            groupes = [{"name": "direction"}] if "/100/" in chemin else []
            return httpx.Response(200, json={"restrictions": {"user": {"results": []},
                                                              "group": {"results": groupes}}})
        if chemin.endswith("/attachments"):
            id_page = chemin.split("/")[-2]
            return httpx.Response(200, json={"results": (pieces or {}).get(id_page, [])})
        if chemin.startswith("/wiki/download/"):
            if telecharges is not None:
                telecharges.append(chemin)
            return httpx.Response(200, content=PDF_TEXTE.read_bytes())
        if chemin.endswith("/labels"):
            return httpx.Response(200, json={"results": [{"name": "confidentiel"}]})
        if chemin == "/wiki/rest/api/user":
            return httpx.Response(200, json={"displayName": "Camille"})
        return httpx.Response(404)

    return httpx.MockTransport(repondre)


def test_connecteur_lit_les_vrais_droits_et_les_restrictions_heritees():
    pages = [
        {"id": "100", "title": "Projet secret", "version": {"number": 3, "authorId": "a"},
         "body": {"storage": {"value": "<p>Parent</p>"}}, "_links": {"webui": "/spaces/RH/pages/100"}},
        {"id": "101", "title": "Sous-page", "version": {"number": 1, "authorId": "a"},
         "body": {"storage": {"value": "<p>Enfant</p>"}}, "_links": {"webui": "/spaces/RH/pages/101"}},
    ]
    client = httpx.Client(base_url="https://exemple.atlassian.net", transport=_transport(pages))
    c = ConnecteurConfluence(client, ["RH"], mode_droits="confluence")

    docs = {d.id: d for d in c.documents()}
    assert set(docs) == {"100", "101"}  # les deux pages de résultats ont été lues
    rh, direction = frozenset({"rh"}), frozenset({"direction"})
    assert docs["100"].acces == [rh, direction]
    assert docs["101"].acces == [rh, direction]  # la restriction du parent s'applique à l'enfant
    assert docs["101"].etiquettes == ["confidentiel"] and docs["101"].auteur == "Camille"
    assert docs["101"].url == "https://exemple.atlassian.net/wiki/spaces/RH/pages/101"
    assert c.etat()["101"] == (1, [rh, direction])


def test_piece_jointe_pdf_lue_avec_les_droits_de_sa_page():
    pages = [{"id": "100", "title": "Accueil", "version": {"number": 1, "authorId": "a"},
              "body": {"storage": {"value": "<p>Bienvenue</p>"}}, "_links": {"webui": "/p/100"}}]
    pieces = {"100": [
        {"id": "att7", "title": "charte.pdf", "mediaType": "application/pdf", "version": {"number": 2},
         "downloadLink": "/download/attachments/100/charte.pdf", "_links": {"webui": "/a/7"}},
        {"id": "att8", "title": "photo.png", "mediaType": "image/png", "version": {"number": 1},
         "downloadLink": "/download/attachments/100/photo.png"},
    ]}
    telecharges = []
    client = httpx.Client(base_url="https://exemple.atlassian.net",
                          transport=_transport(pages, pieces, telecharges))
    c = ConnecteurConfluence(client, ["RH"], mode_droits="confluence")

    etat = c.etat()
    assert set(etat) == {"100", "att7"}  # l'image n'est pas suivie
    assert etat["att7"][1] == etat["100"][1]  # mêmes droits que la page

    # Seule la pièce jointe a changé : on ne télécharge qu'elle, pas la page.
    docs = list(c.documents(seulement={"att7"}))
    assert [d.id for d in docs] == ["att7"] and len(telecharges) == 1
    pj = docs[0]
    assert pj.titre == "Accueil › charte.pdf" and pj.extraction == "texte" and pj.page_parente == "100"
    assert "VPN" in pj.texte and pj.version == 2
