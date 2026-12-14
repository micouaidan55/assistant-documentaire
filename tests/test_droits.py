"""Preuve qu'un utilisateur ne reçoit jamais un passage qu'il n'a pas le droit de lire."""

import pytest

from assistant_doc.config import lire_yaml, utilisateurs
from assistant_doc.droits import (
    acces_depuis_fichier,
    acces_depuis_permissions_espace,
    peut_lire,
    verrou_restriction_page,
)
from assistant_doc.index import Index
from assistant_doc.ingestion import decouper
from assistant_doc.modeles import Document, Utilisateur
from assistant_doc.recherche import chercher, mots
from demo.contenu import ESPACES

U = utilisateurs()


@pytest.fixture(scope="module")
def index_demo() -> Index:
    """Le contenu de démo, découpé et indexé comme le ferait la synchro (droits du fichier)."""
    config = lire_yaml("droits.yaml")
    index = Index()
    for e in ESPACES:
        for i, p in enumerate(e["pages"]):
            doc = Document("confluence", f"{e['cle']}-{i}", p["titre"], p["corps"], "", e["cle"],
                           1, "", "", p["etiquettes"], acces_depuis_fichier(e["cle"], config))
            index.ajouter(doc.id, 1, decouper(doc))
    return index


# --- Le cas de la démo : même question, trois réponses ------------------------

def _textes(index, qui, question):
    return " ".join(p.texte for p, _ in chercher(index, U[qui], question, k=10))


def test_budget_formation_paul_ne_voit_rien(index_demo):
    assert chercher(index_demo, U["paul"], "budget formation") == []


def test_budget_formation_camille_voit_rh_mais_pas_le_rachat(index_demo):
    textes = _textes(index_demo, "camille", "budget formation")
    assert "18 000" in textes
    assert "25 000" not in textes and "Héliotrope" not in textes


def test_budget_formation_sophie_voit_la_direction_pas_les_rh(index_demo):
    resultats = chercher(index_demo, U["sophie"], "budget formation", k=10)
    assert {p.espace for p, _ in resultats} <= {"TOUS", "DIR"}
    assert "25 000" in " ".join(p.texte for p, _ in resultats)


# --- La garantie générale : aucune fuite, quelle que soit la question ----------

def test_aucun_passage_interdit_quelle_que_soit_la_question(index_demo):
    """Chaque mot de chaque passage sert de question, pour chaque utilisateur."""
    questions = {m for p in index_demo.passages.values() for m in mots(p.titre + " " + p.texte)}
    assert len(questions) > 200
    for u in U.values():
        for q in questions:
            for p, _ in chercher(index_demo, u, q, k=50):
                assert peut_lire(u, p.acces), f"{u.identifiant} a reçu {p.id} pour « {q} »"


def test_chaque_passage_garde_les_droits_de_sa_page(index_demo):
    for p in index_demo.passages.values():
        assert p.acces == acces_depuis_fichier(p.espace, lire_yaml("droits.yaml"))


# --- Les règles elles-mêmes ---------------------------------------------------

def test_refus_par_defaut_si_droits_inconnus():
    assert not peut_lire(U["sophie"], [])
    assert acces_depuis_fichier("ESPACE_INCONNU", lire_yaml("droits.yaml")) == []


def test_restriction_de_page_s_ajoute_aux_droits_de_l_espace():
    acces = [frozenset({"tous"}), frozenset({"rh", "user:42"})]
    assert peut_lire(U["camille"], acces)
    assert not peut_lire(U["paul"], acces)
    assert peut_lire(Utilisateur("x", "x", frozenset({"tous"}), compte="42"), acces)
    # Être dans le bon groupe pour la page ne suffit pas si l'espace est fermé.
    assert not peut_lire(Utilisateur("y", "y", frozenset({"rh"})), [frozenset({"direction"}), frozenset({"rh"})])


def test_lecture_des_vrais_droits_confluence():
    """Forme réelle de GET /wiki/api/v2/spaces/{id}/permissions (identifiants inventés)."""
    perms = [
        {"principal": {"type": "access-class", "id": "ALL_PRODUCT_ADMINS"},
         "operation": {"key": "read", "targetType": "space"}},
        {"principal": {"type": "access-class", "id": "ALL_LICENSED_USERS"},
         "operation": {"key": "create", "targetType": "page"}},
        {"principal": {"type": "group", "id": "g-rh"}, "operation": {"key": "read", "targetType": "space"}},
        {"principal": {"type": "user", "id": "42"}, "operation": {"key": "read", "targetType": "space"}},
    ]
    acces = acces_depuis_permissions_espace(perms, {"g-rh": "rh"}.__getitem__)
    assert acces == [frozenset({"rh", "user:42"})]
    # Les administrateurs du site ne rendent pas l'espace public, et « créer » n'est pas « lire ».
    assert not peut_lire(U["paul"], acces)


def test_espace_ouvert_a_tous_dans_confluence():
    perms = [{"principal": {"type": "access-class", "id": "ALL_LICENSED_USERS"},
              "operation": {"key": "read", "targetType": "space"}}]
    assert acces_depuis_permissions_espace(perms, str) == [frozenset({"tous"})]


def test_restriction_de_page_lue_depuis_l_api():
    vide = {"restrictions": {"user": {"results": []}, "group": {"results": []}}}
    assert verrou_restriction_page(vide) is None
    r = {"restrictions": {"user": {"results": [{"accountId": "42"}]},
                          "group": {"results": [{"name": "rh"}]}}}
    assert verrou_restriction_page(r) == frozenset({"rh", "user:42"})
