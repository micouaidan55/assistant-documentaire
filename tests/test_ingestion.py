from assistant_doc.ingestion import decouper, html_vers_texte
from assistant_doc.modeles import Document


def test_texte_garde_titres_listes_et_tableaux():
    html = ("<h2>Plafonds</h2><ul><li>repas : 20 euros</li></ul>"
            "<table><tr><th>Poste</th><th>Salaire</th></tr><tr><td>Opérateur</td><td>2 050</td></tr></table>")
    assert html_vers_texte(html).splitlines() == [
        "## Plafonds", "- repas : 20 euros", "Poste | Salaire", "Opérateur | 2 050"]


def test_decoupage_par_intertitre_et_metadonnees_recopiees():
    html = "<h2>Horaires</h2><p>8 h à 17 h</p><h2>Absences</h2><p>Prévenir avant 9 h 30</p>"
    doc = Document("confluence", "7", "Règlement", html, "u", "TOUS", 4, "2026-12-14", "Michael",
                   ["rh"], [frozenset({"tous"})])
    passages = decouper(doc)
    assert [p.texte.splitlines()[0] for p in passages] == ["## Horaires", "## Absences"]
    assert all(p.version == 4 and p.etiquettes == ["rh"] and p.acces == doc.acces for p in passages)


def test_section_trop_longue_coupee():
    html = "".join(f"<p>Phrase numéro {i} assez longue pour remplir.</p>" for i in range(60))
    doc = Document("confluence", "8", "Long", html, "", "TOUS", 1, "", "", [], [frozenset({"tous"})])
    passages = decouper(doc, taille=300)
    assert len(passages) > 5 and all(len(p.texte) <= 300 for p in passages)
