"""Extraction du texte d'un PDF, page par page, avec OCR quand la page est une image.

Un PDF « numérique » contient son texte : on le lit directement, c'est exact et
gratuit. Un PDF « scanné » ne contient qu'une photo de page : il faut l'OCR
(reconnaissance optique de caractères), ici Tesseract en français. L'OCR peut se
tromper : on garde sa confiance moyenne dans les métadonnées pour le signaler.
"""

import io
from dataclasses import dataclass

MIN_CARACTERES = 20  # en dessous, la page est considérée comme une image
ECHELLE_OCR = 300 / 72  # rendu à 300 points par pouce, la résolution conseillée pour Tesseract


@dataclass
class PageExtraite:
    numero: int
    texte: str
    methode: str  # "texte" ou "ocr"
    confiance: float | None = None  # confiance moyenne de l'OCR, de 0 à 100


def _ocr(page_pdf) -> tuple[str, float]:
    import pytesseract

    image = page_pdf.render(scale=ECHELLE_OCR).to_pil().convert("L")
    donnees = pytesseract.image_to_data(image, lang="fra", output_type=pytesseract.Output.DICT)
    confiances = [float(c) for c, mot in zip(donnees["conf"], donnees["text"]) if mot.strip() and float(c) >= 0]
    texte = pytesseract.image_to_string(image, lang="fra")
    return texte, (sum(confiances) / len(confiances) if confiances else 0.0)


def extraire_pdf(octets: bytes) -> list[PageExtraite]:
    import pypdfium2
    from pypdf import PdfReader

    lecteur = PdfReader(io.BytesIO(octets))
    rendu = None
    pages = []
    for i, page in enumerate(lecteur.pages):
        texte = (page.extract_text() or "").strip()
        if len(texte) >= MIN_CARACTERES:
            pages.append(PageExtraite(i + 1, texte, "texte"))
            continue
        rendu = rendu or pypdfium2.PdfDocument(octets)
        texte_ocr, confiance = _ocr(rendu[i])
        texte_ocr = "\n".join(l for l in texte_ocr.splitlines() if l.strip())  # l'OCR laisse des lignes vides
        pages.append(PageExtraite(i + 1, texte_ocr, "ocr", round(confiance, 1)))
    return pages


def resume_methode(pages: list[PageExtraite]) -> tuple[str, float | None]:
    """Méthode du document entier, et la plus basse confiance OCR de ses pages."""
    methodes = {p.methode for p in pages}
    methode = methodes.pop() if len(methodes) == 1 else "mixte"
    confiances = [p.confiance for p in pages if p.confiance is not None]
    return methode, (min(confiances) if confiances else None)
