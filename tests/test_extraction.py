import shutil
from pathlib import Path

import pytest

from assistant_doc.extraction import extraire_pdf, resume_methode
from assistant_doc.ingestion import decouper
from assistant_doc.modeles import Document

PIECES = Path(__file__).resolve().parents[1] / "demo" / "pieces_jointes"


def test_pdf_numerique_lu_sans_ocr():
    pages = extraire_pdf((PIECES / "charte-informatique.pdf").read_bytes())
    assert resume_methode(pages) == ("texte", None)
    assert "clés USB personnelles sont interdites" in pages[0].texte


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="Tesseract n'est pas installé")
def test_pdf_scanne_lu_par_ocr_avec_sa_confiance():
    pages = extraire_pdf((PIECES / "consignes-incendie-scan.pdf").read_bytes())
    methode, confiance = resume_methode(pages)
    assert methode == "ocr" and confiance > 80
    texte = pages[0].texte
    assert "parking nord" in texte and "monte-charge" in texte
    assert "\n\n" not in texte


def test_texte_extrait_decoupe_avec_ses_metadonnees():
    doc = Document("confluence", "att1", "Page › scan.pdf", "", "", "RH", 1, "", "", [], [frozenset({"rh"})],
                   texte="Montant : 1 150 euros.", extraction="ocr", confiance_ocr=91.0)
    (p,) = decouper(doc)
    assert p.texte == "Montant : 1 150 euros." and p.extraction == "ocr" and p.confiance_ocr == 91.0
