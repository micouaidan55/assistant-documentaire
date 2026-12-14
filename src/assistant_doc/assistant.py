"""Le pipeline complet : question → recherche filtrée par les droits → verrou → Claude → réponse citée."""

import time
from dataclasses import dataclass, field

from .config import CONFIG
from .index import Index
from .modeles import Passage, Utilisateur
from .recherche import chercher_hybride
from .reponse import Citation, generer

# Sous cette note du reclasseur, aucun passage n'est jugé assez proche : on refuse sans appeler Claude.
# Calibrée le 14/12/2026 sur la moitié « reglage » du jeu evals/questions.yaml (22 questions) : milieu de
# l'intervalle qui garde toutes les questions répondables (note mini 0,86) et arrête toutes les autres
# (note maxi 0,40). Vérifiée sur la moitié « test » : voir evals/README.md. Ancienne valeur : 0,5.
SEUIL_REFUS = 0.63
MESSAGE_REFUS = "Je ne trouve pas la réponse dans les documents que vous pouvez consulter."


@dataclass
class Reponse:
    texte: str
    citations: list[Citation] = field(default_factory=list)
    refus: bool = False
    raison_refus: str | None = None
    passages: list[tuple[Passage, float]] = field(default_factory=list)  # ce que Claude a reçu
    appel_claude: bool = False
    cout_usd: float = 0.0
    duree_s: float = 0.0
    ticket: str | None = None  # ticket Jira « document manquant », si signalé


class Assistant:
    def __init__(self, index: Index, vecteurs, vectoriseur, reclasseur, client, consigne: str | None = None,
                 signaleur=None):
        self.signaleur = signaleur  # SignaleurJira, ou None pour ne rien signaler
        self.index, self.vecteurs = index, vecteurs
        self.vectoriseur, self.reclasseur, self.client = vectoriseur, reclasseur, client
        self.consigne = consigne or (CONFIG / "consigne.md").read_text()

    def repondre(self, utilisateur: Utilisateur, question: str) -> Reponse:
        r = self._repondre(utilisateur, question)
        if r.refus and self.signaleur:
            r.ticket, _ = self.signaleur.signaler(question, utilisateur, r.raison_refus or "")
        return r

    def _repondre(self, utilisateur: Utilisateur, question: str) -> Reponse:
        debut = time.perf_counter()
        question = question.strip()[:1000]
        notes = chercher_hybride(self.index, self.vecteurs, utilisateur, question, self.vectoriseur, self.reclasseur)
        if not notes or max(n for _, n in notes) < SEUIL_REFUS:
            meilleure = max((n for _, n in notes), default=0.0)
            return Reponse(MESSAGE_REFUS, refus=True, passages=notes,
                           raison_refus=f"Meilleure note {meilleure:.2f} sous le seuil {SEUIL_REFUS}.",
                           duree_s=time.perf_counter() - debut)

        g = generer(question, [p for p, _ in notes], self.client, self.consigne)
        return Reponse(
            texte=MESSAGE_REFUS if g.refus else g.texte,
            citations=g.citations,
            refus=g.refus,
            raison_refus=g.raison_refus,
            passages=notes,
            appel_claude=True,
            cout_usd=g.cout_usd,
            duree_s=time.perf_counter() - debut,
        )


def charger_assistant(signaler: bool = False) -> Assistant:
    import anthropic

    from .atlassian import client_atlassian
    from .lacunes import SignaleurJira

    from .config import CHEMIN_INDEX, CHEMIN_VECTEURS, PROJET_JIRA
    from .reclassement import ReclasseurVoyage
    from .vecteurs import Vecteurs, VectoriseurVoyage

    return Assistant(Index(CHEMIN_INDEX), Vecteurs(CHEMIN_VECTEURS), VectoriseurVoyage(), ReclasseurVoyage(),
                     anthropic.Anthropic(),
                     signaleur=SignaleurJira(client_atlassian(), PROJET_JIRA) if signaler else None)
