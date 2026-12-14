"""Les droits tiennent jusqu'à Claude : il ne reçoit jamais un passage interdit.

Tout est simulé (vecteurs, reclasseur, Claude) : ces tests ne coûtent rien et ne demandent aucune clé.
"""

from types import SimpleNamespace as NS

import numpy as np
import pytest

from assistant_doc.assistant import MESSAGE_REFUS, SEUIL_REFUS, Assistant
from assistant_doc.config import lire_yaml, utilisateurs
from assistant_doc.droits import acces_depuis_fichier, peut_lire
from assistant_doc.index import Index
from assistant_doc.ingestion import decouper
from assistant_doc.modeles import Document
from assistant_doc.recherche import mots
from assistant_doc.vecteurs import Vecteurs, texte_a_vectoriser
from demo.contenu import ESPACES

U = utilisateurs()


class VectoriseurFactice:
    """Vecteur = sac de mots haché sur 64 cases : assez pour que le sens « marche » dans les tests."""

    def vectoriser(self, textes, type_entree):
        m = np.zeros((len(textes), 64), np.float32)
        for i, t in enumerate(textes):
            for w in mots(t):
                m[i, hash(w) % 64] += 1
        return m / np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)


class ReclasseurFactice:
    """Note = part des mots de la question présents dans le passage."""

    def reclasser(self, question, textes, top_k):
        q = set(mots(question))
        notes = [(i, len(q & set(mots(t))) / max(len(q), 1)) for i, t in enumerate(textes)]
        return sorted(notes, key=lambda x: -x[1])[:top_k]


class ClaudeFactice:
    """Enregistre ce qu'il reçoit et cite le premier passage."""

    def __init__(self, texte="Réponse.", citer=True):
        self.recus: list[dict] = []
        self.texte, self.citer = texte, citer
        self.beta = NS(messages=NS(create=self._create))

    def _create(self, **params):
        self.recus.append(params)
        blocs = [b for b in params["messages"][0]["content"] if b["type"] == "search_result"]
        cits = [NS(type="search_result_location", search_result_index=0,
                   cited_text=blocs[0]["content"][0]["text"][:40])] if self.citer else []
        return NS(stop_reason="end_turn", model="claude-sonnet-5-5",
                  usage=NS(input_tokens=1000, output_tokens=100),
                  content=[NS(type="text", text=self.texte, citations=cits)])


@pytest.fixture(scope="module")
def base():
    config = lire_yaml("droits.yaml")
    index = Index()
    for e in ESPACES:
        for i, p in enumerate(e["pages"]):
            doc = Document("confluence", f"{e['cle']}-{i}", p["titre"], p["corps"], f"https://x/{e['cle']}/{i}",
                           e["cle"], 1, "2026-12-14", "", p["etiquettes"], acces_depuis_fichier(e["cle"], config))
            index.ajouter(doc.id, 1, decouper(doc))
    vecteurs = Vecteurs()
    vecteurs.completer([texte_a_vectoriser(p.titre, p.texte) for p in index.passages.values()], VectoriseurFactice())
    return index, vecteurs


def _assistant(base, claude):
    index, vecteurs = base
    return Assistant(index, vecteurs, VectoriseurFactice(), ReclasseurFactice(), claude, consigne="consigne")


def _textes_envoyes(claude) -> list[str]:
    return [b["content"][0]["text"] for appel in claude.recus
            for b in appel["messages"][0]["content"] if b["type"] == "search_result"]


def test_camille_claude_ne_recoit_que_des_passages_lisibles(base):
    claude = ClaudeFactice()
    r = _assistant(base, claude).repondre(U["camille"], "Quel est le budget formation 2027 ?")
    assert r.appel_claude and not r.refus
    envoyes = " ".join(_textes_envoyes(claude))
    assert "18 000" in envoyes and "25 000" not in envoyes and "Héliotrope" not in envoyes
    assert all(peut_lire(U["camille"], p.acces) for p, _ in r.passages)


def test_paul_refus_sans_appeler_claude(base):
    claude = ClaudeFactice()
    r = _assistant(base, claude).repondre(U["paul"], "Quel est le budget formation 2027 ?")
    assert r.refus and not r.appel_claude and claude.recus == []
    assert r.texte == MESSAGE_REFUS


def test_aucune_question_ne_fait_fuiter_un_passage_vers_claude(base):
    index, _ = base
    questions = sorted({p.titre for p in index.passages.values()})
    for u in U.values():
        claude = ClaudeFactice()
        a = _assistant(base, claude)
        for q in questions:
            a.repondre(u, q)
        lisibles = {p.texte for p in index.passages.values() if peut_lire(u, p.acces)}
        assert claude.recus, f"{u.identifiant} n'a jamais appelé Claude : test sans valeur"
        assert set(_textes_envoyes(claude)) <= lisibles, f"fuite vers Claude pour {u.identifiant}"


def test_reponse_sans_citation_devient_un_refus(base):
    r = _assistant(base, ClaudeFactice(citer=False)).repondre(U["paul"], "Combien de jours de télétravail ?")
    assert r.appel_claude and r.refus and r.texte == MESSAGE_REFUS


def test_balise_refus_de_claude(base):
    r = _assistant(base, ClaudeFactice(texte="[REFUS] Rien sur ce point.")).repondre(
        U["paul"], "Combien de jours de télétravail ?")
    assert r.refus and r.texte == MESSAGE_REFUS


def test_citation_pointe_vers_la_page(base):
    r = _assistant(base, ClaudeFactice()).repondre(U["paul"], "Combien de jours de télétravail ?")
    assert r.citations[0].titre == "Télétravail" and r.citations[0].url.startswith("https://x/TOUS/")
    assert r.cout_usd > 0 and SEUIL_REFUS == 0.63


def test_refus_signale_dans_jira_si_demande(base):
    class Signaleur:
        def __init__(self):
            self.appels = []

        def signaler(self, question, utilisateur, raison):
            self.appels.append((question, utilisateur.identifiant))
            return "SCRUM-99", True

    index, vecteurs = base
    sig = Signaleur()
    a = Assistant(index, vecteurs, VectoriseurFactice(), ReclasseurFactice(), ClaudeFactice(),
                  consigne="c", signaleur=sig)
    assert a.repondre(U["paul"], "Quel est le budget formation 2027 ?").ticket == "SCRUM-99"
    assert a.repondre(U["paul"], "Combien de jours de télétravail ?").ticket is None  # réponse trouvée
    assert sig.appels == [("Quel est le budget formation 2027 ?", "paul")]
