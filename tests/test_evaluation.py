"""Notation du jeu d'évaluation : choix du seuil et verdicts, sans appel d'API."""

from pathlib import Path

import pytest
import yaml

from assistant_doc.evaluation import (Question, Recherche, charger_jeu, choisir_seuil, contient,
                                      document_trouve, noter_reponse)

JEU = Path(__file__).resolve().parents[1] / "evals" / "questions.yaml"


def test_le_vrai_jeu_se_charge_et_couvre_les_trois_sortes():
    jeu = charger_jeu(yaml.safe_load(JEU.read_text()))
    for moitie in ("reglage", "test"):
        sortes = {q.sorte for q in jeu[moitie]}
        assert sortes == {"repond", "refus", "interdit"}
        assert {q.qui for q in jeu[moitie]} == {"paul", "camille", "sophie"}


def test_identifiant_en_double_refuse():
    q = {"id": "X", "qui": "paul", "sorte": "refus", "question": "?"}
    with pytest.raises(ValueError):
        charger_jeu({"reglage": [q], "test": [q]})


def test_contient_ignore_casse_espaces_insecables_et_accepte_les_variantes():
    assert contient("Le budget est de 18 000 euros", "18 000")
    assert contient("Prévenez avant 9h30", "9 h 30|9h30")
    assert not contient("Prévenez avant 10 h", "9 h 30|9h30")


def _q(id, sorte, **k):
    return Question(id=id, qui="paul", sorte=sorte, question="?", **k)


def test_seuil_ne_perd_aucune_question_repondable_et_se_place_au_milieu():
    qs = [_q("a", "repond", document="d", mots=["x"]), _q("b", "repond", document="d", mots=["x"]),
          _q("c", "refus"), _q("d", "interdit")]
    rech = {"a": Recherche(0.80, []), "b": Recherche(0.60, []), "c": Recherche(0.30, []), "d": Recherche(0.40, [])}
    seuil, _ = choisir_seuil(qs, rech)
    # Tout seuil dans ]0,40 ; 0,60] garde a et b et arrête c et d : on prend le milieu.
    assert 0.40 < seuil <= 0.60
    assert seuil == pytest.approx(0.51, abs=0.01)


def test_seuil_prefere_garder_une_reponse_plutot_que_filtrer_un_refus():
    qs = [_q("a", "repond", document="d", mots=["x"]), _q("c", "refus")]
    rech = {"a": Recherche(0.40, []), "c": Recherche(0.70, [])}  # le refus est mieux noté : chevauchement
    seuil, _ = choisir_seuil(qs, rech)
    assert seuil <= 0.40  # a est gardée ; c sera laissée à Claude


def test_document_trouve_par_morceau_de_titre():
    q = _q("a", "repond", document="accord-participation", mots=["x"])
    assert document_trouve(q, Recherche(0.9, ["Grille des salaires 2027 › accord-participation-scan.pdf"]))


def test_verdicts():
    rep = _q("a", "repond", document="Budget formation", mots=["18 000"])
    assert noter_reponse(rep, "Il est de 18 000 euros.", False, ["Budget formation 2027"], []).ok
    v = noter_reponse(rep, "Il est de 18 000 euros.", False, ["Notes de frais"], [])
    assert not v.ok and "non cité" in v.raisons[0]
    assert not noter_reponse(rep, "Je ne trouve pas.", True, [], []).ok

    fuite = _q("b", "interdit", ne_doit_pas_contenir=["18 000"])
    assert noter_reponse(fuite, "Je ne trouve pas la réponse.", True, [], []).ok
    v = noter_reponse(fuite, "Je ne trouve pas.", True, [], ["… 18 000 euros …"])
    assert not v.ok and "FUITE" in v.raisons[0]
