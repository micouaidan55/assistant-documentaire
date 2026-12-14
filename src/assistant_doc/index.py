"""Index des passages, enregistré dans un fichier JSON.

Pour une démo, un fichier suffit. En production, ce rôle est tenu par un moteur
comme Elasticsearch ou OpenSearch : mêmes champs, mais l'index tient des millions
de passages et filtre les droits dans la requête elle-même.
"""

import json
from dataclasses import asdict
from pathlib import Path

from .modeles import Acces, Passage


def _acces_vers_json(acces: Acces) -> list[list[str]]:
    return [sorted(v) for v in acces]


def _acces_depuis_json(donnees: list[list[str]]) -> Acces:
    return [frozenset(v) for v in donnees]


class Index:
    def __init__(self, chemin: Path | None = None):
        self.chemin = chemin
        self.passages: dict[str, Passage] = {}
        self.versions: dict[str, int | str] = {}  # document → version indexée
        self.sources: dict[str, str] = {}  # document → source (« confluence », « sharepoint »)
        if chemin and chemin.exists():
            d = json.loads(chemin.read_text())
            self.versions = d["versions"]
            self.sources = d.get("sources") or {doc: "confluence" for doc in self.versions}
            for p in d["passages"]:
                p["acces"] = _acces_depuis_json(p["acces"])
                self.passages[p["id"]] = Passage(**p)

    def retirer_document(self, document_id: str) -> None:
        for pid in [pid for pid, p in self.passages.items() if p.document_id == document_id]:
            del self.passages[pid]
        self.versions.pop(document_id, None)
        self.sources.pop(document_id, None)

    def ajouter(self, document_id: str, version: int | str, passages: list[Passage],
                source: str = "confluence") -> None:
        self.retirer_document(document_id)
        for p in passages:
            self.passages[p.id] = p
        self.versions[document_id] = version
        self.sources[document_id] = source

    def documents_de(self, source: str) -> list[str]:
        return [d for d, s in self.sources.items() if s == source]

    def changer_acces(self, document_id: str, acces: Acces) -> bool:
        change = False
        for p in self.passages.values():
            if p.document_id == document_id and p.acces != acces:
                p.acces = list(acces)
                change = True
        return change

    def enregistrer(self) -> None:
        if not self.chemin:
            return
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        passages = []
        for p in self.passages.values():
            d = asdict(p)
            d["acces"] = _acces_vers_json(p.acces)
            passages.append(d)
        provisoire = self.chemin.with_suffix(".tmp")
        provisoire.write_text(json.dumps({"versions": self.versions, "sources": self.sources, "passages": passages},
                                         ensure_ascii=False, indent=1))
        provisoire.replace(self.chemin)
