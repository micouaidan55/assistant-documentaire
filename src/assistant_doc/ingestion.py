"""Ingestion : du HTML de la page aux passages prêts à chercher.

1. extraire le texte (en gardant titres, listes et tableaux lisibles) ;
2. découper en passages qui suivent les intertitres, de taille limitée ;
3. recopier sur chaque passage les métadonnées et les droits du document.
"""

import re
from html.parser import HTMLParser

from .modeles import Document, Passage

TAILLE_MAX = 800  # caractères par passage

_BLOCS = {"p", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "div", "br", "table", "ul", "ol"}


class _Extracteur(HTMLParser):
    def __init__(self):
        super().__init__()
        self.lignes: list[str] = []
        self.courant: list[str] = []
        self.titre = False

    def _fin_ligne(self):
        ligne = re.sub(r"\s+", " ", "".join(self.courant)).strip()
        if ligne:
            self.lignes.append(("## " + ligne) if self.titre else ligne)
        self.courant = []

    def handle_starttag(self, tag, attrs):
        if tag in _BLOCS:
            self._fin_ligne()
        if re.fullmatch(r"h[1-6]", tag):
            self.titre = True
        if tag == "li":
            self.courant.append("- ")
        if tag in ("td", "th") and self.courant:
            self.courant.append(" | ")

    def handle_endtag(self, tag):
        if tag in _BLOCS:
            self._fin_ligne()
        if re.fullmatch(r"h[1-6]", tag):
            self.titre = False

    def handle_data(self, data):
        self.courant.append(data)


def html_vers_texte(html: str) -> str:
    e = _Extracteur()
    e.feed(html)
    e.close()
    e._fin_ligne()
    return "\n".join(e.lignes)


def _sections(texte: str) -> list[str]:
    """Coupe avant chaque intertitre (lignes « ## »)."""
    sections, courante = [], []
    for ligne in texte.splitlines():
        if ligne.startswith("## ") and courante:
            sections.append("\n".join(courante))
            courante = []
        courante.append(ligne)
    if courante:
        sections.append("\n".join(courante))
    return sections


def _limiter(section: str, taille: int) -> list[str]:
    """Une section trop longue est coupée entre deux lignes, jamais au milieu d'une phrase courte."""
    morceaux, courant = [], ""
    for ligne in section.splitlines():
        if courant and len(courant) + len(ligne) + 1 > taille:
            morceaux.append(courant)
            courant = ""
        courant = f"{courant}\n{ligne}" if courant else ligne
    if courant:
        morceaux.append(courant)
    return morceaux


def decouper(doc: Document, taille: int = TAILLE_MAX) -> list[Passage]:
    texte = doc.texte if doc.texte is not None else html_vers_texte(doc.contenu_html)
    morceaux = [m for s in _sections(texte) for m in _limiter(s, taille)]
    return [
        Passage(
            id=f"{doc.source}:{doc.id}:{i}",
            texte=m,
            titre=doc.titre,
            url=doc.url,
            source=doc.source,
            espace=doc.espace,
            document_id=doc.id,
            version=doc.version,
            modifie_le=doc.modifie_le,
            auteur=doc.auteur,
            etiquettes=list(doc.etiquettes),
            acces=list(doc.acces),
            extraction=doc.extraction,
            confiance_ocr=doc.confiance_ocr,
        )
        for i, m in enumerate(morceaux)
    ]
