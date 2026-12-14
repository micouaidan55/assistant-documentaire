"""Appel à Claude avec les passages en blocs `search_result` (citations natives de l'API).

Repris et simplifié du moteur assistant-rh-pme. Modèle et effort repris aussi :
Sonnet 5.5 en effort « low » y a été choisi par la mesure (aussi juste qu'Opus
sur 80 questions, pour moins de la moitié du prix).
"""

from dataclasses import dataclass, field
from typing import Any

from .modeles import Passage

MODELE = "claude-sonnet-5-5"
EFFORT = "low"
MAX_TOKENS = 2000
BALISE_REFUS = "[REFUS]"
BETA_REPLI = "server-side-fallback-2026-07-01"
PRIX = {"claude-sonnet-5-5": (2.0, 10.0, 0.10), "claude-opus-5-5": (4.0, 20.0, 0.20)}  # $ / million de jetons


@dataclass
class Citation:
    passage_id: str
    titre: str
    url: str
    texte_cite: str


@dataclass
class Generation:
    texte: str
    citations: list[Citation] = field(default_factory=list)
    refus: bool = False
    raison_refus: str | None = None
    cout_usd: float = 0.0
    usage: Any = None


def blocs_search_result(passages: list[Passage]) -> list[dict]:
    return [{
        "type": "search_result",
        "source": p.url or f"confluence:{p.document_id}",
        "title": f"{p.titre} (espace {p.espace}, version {p.version}, modifiée le {p.modifie_le[:10] or 'inconnue'})",
        "content": [{"type": "text", "text": p.texte}],
        "citations": {"enabled": True},
    } for p in passages]


def cout(usage, modele: str) -> float:
    entree, sortie, cache = PRIX.get(modele, PRIX["claude-opus-5-5"])
    n = lambda champ: getattr(usage, champ, None) or 0  # noqa: E731
    return (n("input_tokens") * entree + n("output_tokens") * sortie
            + n("cache_read_input_tokens") * cache
            + n("cache_creation_input_tokens") * entree * 1.25) / 1_000_000


def generer(question: str, passages: list[Passage], client, consigne: str, modele: str = MODELE) -> Generation:
    reponse = client.beta.messages.create(
        model=modele,
        max_tokens=MAX_TOKENS,
        output_config={"effort": EFFORT},
        system=[{"type": "text", "text": consigne, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": blocs_search_result(passages) + [{"type": "text", "text": question}]}],
        betas=[BETA_REPLI],
        fallbacks="default",  # si le modèle décline, l'API rejoue la demande sur un modèle de repli
    )
    prix = cout(reponse.usage, getattr(reponse, "model", modele) or modele)
    if reponse.stop_reason == "refusal":
        return Generation("", refus=True, raison_refus="Le modèle a refusé de répondre.", cout_usd=prix)
    if reponse.stop_reason == "max_tokens":
        return Generation("", refus=True, raison_refus="Réponse incomplète.", cout_usd=prix)

    contenu = list(reponse.content)
    replis = [i for i, b in enumerate(contenu) if getattr(b, "type", None) == "fallback"]
    if replis:  # seul le texte après le dernier repli vient du modèle qui a répondu
        contenu = contenu[replis[-1] + 1:]

    morceaux, citations = [], []
    for b in contenu:
        if getattr(b, "type", None) != "text":
            continue
        morceaux.append(b.text)
        for c in b.citations or []:
            if getattr(c, "type", None) != "search_result_location":
                continue
            if not 0 <= c.search_result_index < len(passages):
                continue
            p = passages[c.search_result_index]
            cit = Citation(p.id, p.titre, p.url, c.cited_text)
            if cit not in citations:
                citations.append(cit)

    texte = "".join(morceaux).strip()
    if texte.startswith(BALISE_REFUS):
        return Generation(texte.removeprefix(BALISE_REFUS).strip(), refus=True,
                          raison_refus="Les passages ne contiennent pas la réponse.", cout_usd=prix)
    if not citations:
        return Generation("", refus=True, raison_refus="Réponse sans aucune citation.", cout_usd=prix)
    return Generation(texte, citations, cout_usd=prix, usage=reponse.usage)
