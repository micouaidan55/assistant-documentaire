"""Synchronisation incrémentale : ne retélécharger que ce qui a changé."""

from dataclasses import dataclass, field

from .index import Index
from .ingestion import decouper


@dataclass
class Rapport:
    ajoutes: list[str] = field(default_factory=list)
    modifies: list[str] = field(default_factory=list)
    supprimes: list[str] = field(default_factory=list)
    droits_changes: list[str] = field(default_factory=list)
    inchanges: int = 0

    def resume(self) -> str:
        return (f"{len(self.ajoutes)} ajoutée(s), {len(self.modifies)} modifiée(s), "
                f"{len(self.supprimes)} supprimée(s), droits changés sur {len(self.droits_changes)}, "
                f"{self.inchanges} inchangée(s)")


def synchroniser(connecteur, index: Index) -> Rapport:
    r = Rapport()
    etat = connecteur.etat()  # id → (version, droits)
    source = getattr(connecteur, "source", "confluence")
    deja = set(index.documents_de(source))  # chaque source ne touche qu'à ses propres documents

    # 1. Documents disparus de la source : on retire leurs passages.
    for doc_id in [d for d in deja if d not in etat]:
        index.retirer_document(doc_id)
        r.supprimes.append(doc_id)

    # 2. Pages nouvelles ou modifiées : on les télécharge et on les redécoupe.
    a_telecharger = {d for d, (v, _) in etat.items() if d not in deja or index.versions.get(d) != v}
    for doc in connecteur.documents(seulement=a_telecharger):
        (r.modifies if doc.id in deja else r.ajoutes).append(doc.id)
        index.ajouter(doc.id, doc.version, decouper(doc), source)

    # 3. Pages inchangées : on remet quand même leurs droits à jour.
    for doc_id, (_, acces) in etat.items():
        if doc_id in a_telecharger:
            continue
        if index.changer_acces(doc_id, acces):
            r.droits_changes.append(doc_id)
        else:
            r.inchanges += 1

    index.enregistrer()
    return r
