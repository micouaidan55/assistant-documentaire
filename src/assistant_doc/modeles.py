"""Les objets que l'assistant manipule."""

from dataclasses import dataclass, field

# Les droits d'un document sont une liste de « verrous ».
# Pour lire, il faut ouvrir CHAQUE verrou ; on ouvre un verrou si on possède
# AU MOINS UNE de ses clés (un groupe, ou « user:<identifiant> »).
#   [{"rh"}]                      → réservé au groupe rh
#   [{"tous"}, {"rh", "user:42"}] → espace ouvert, mais page restreinte à rh ou à la personne 42
Acces = list[frozenset[str]]


@dataclass
class Document:
    """Une page (ou un fichier) telle que la source la donne, avant découpage."""

    source: str  # "confluence" ou "sharepoint"
    id: str
    titre: str
    contenu_html: str
    url: str
    espace: str  # clé de l'espace Confluence, ou nom du site SharePoint
    version: int
    modifie_le: str  # date ISO
    auteur: str
    etiquettes: list[str] = field(default_factory=list)
    acces: Acces = field(default_factory=list)
    # Pour une pièce jointe : texte déjà extrait (contenu_html reste vide), et comment il l'a été.
    texte: str | None = None
    extraction: str = "html"  # "html", "texte" (PDF numérique), "ocr" (PDF scanné) ou "mixte"
    confiance_ocr: float | None = None
    page_parente: str | None = None  # pour une pièce jointe : identifiant de sa page


@dataclass
class Passage:
    """Un morceau de document, avec tout ce qu'il faut pour le citer et le filtrer."""

    id: str  # "<source>:<id document>:<numéro>"
    texte: str
    titre: str
    url: str
    source: str
    espace: str
    document_id: str
    version: int
    modifie_le: str
    auteur: str
    etiquettes: list[str]
    acces: Acces
    extraction: str = "html"
    confiance_ocr: float | None = None


@dataclass
class Utilisateur:
    identifiant: str
    nom: str
    groupes: frozenset[str]
    compte: str | None = None  # identifiant de compte Atlassian, si connu

    def cles(self) -> frozenset[str]:
        return self.groupes | ({f"user:{self.compte}"} if self.compte else set())
