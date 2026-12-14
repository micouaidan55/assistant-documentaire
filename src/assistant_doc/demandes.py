"""Circuit des demandes : formulaire → brouillon préparé par Claude → ticket Jira « à valider ».

On automatise la collecte, pas la décision :
- chaque demande devient UN ticket « Demande » (jamais plus, quoi que dise son texte) ;
- Claude prépare un brouillon (story, critères, questions, doublon probable, priorité suggérée) ;
- le texte d'origine est recopié tel quel, pour que le PO juge sur pièce ;
- c'est le Product Owner qui transforme, ou non, la demande en story.
"""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from .jira import chercher, creer

MODELE = "claude-opus-5-5"
EFFORT = "low"
ETIQUETTES = ["demande", "a-valider"]
CONSIGNE = (Path(__file__).resolve().parents[2] / "config" / "consigne_demandes.md").read_text()


@dataclass
class Demande:
    equipe: str
    besoin: str
    exemple: str = ""
    urgence: str = "normale"  # "faible", "normale" ou "forte", déclarée par le demandeur
    source: str = "formulaire"


class Story(BaseModel):
    en_tant_que: str
    je_veux: str
    pour: str


class Brouillon(BaseModel):
    resume: str
    besoin_reel: str
    story: Story
    criteres: list[str] = Field(min_length=1)
    questions: list[str]
    doublon_de: str
    priorite: Literal["haute", "moyenne", "basse"]
    justification: str
    alerte: str


def _schema() -> dict:
    """Schéma JSON pour les sorties structurées : tous les champs requis, aucun champ en plus."""

    def fermer(s: dict) -> dict:
        if s.get("type") == "object":
            s["additionalProperties"] = False
            s["required"] = list(s.get("properties", {}))
        for v in list(s.get("properties", {}).values()) + list(s.get("$defs", {}).values()):
            fermer(v)
        if isinstance(s.get("items"), dict):
            fermer(s["items"])
        s.pop("title", None)
        s.pop("minLength", None)
        s.pop("minItems", None)  # contrôlé par pydantic après coup
        return s

    return fermer(Brouillon.model_json_schema())


def backlog_ouvert(c_jira, projet: str) -> list[tuple[str, str]]:
    """(clé, titre) des stories et demandes non terminées : ce que Claude compare pour repérer un doublon."""
    tickets = chercher(c_jira, f'project = "{projet}" AND statusCategory != Done AND '
                               f'(issuetype = Story OR labels = "demande")', "summary")
    return [(t["key"], t["fields"]["summary"]) for t in tickets]


def preparer(demande: Demande, backlog: list[tuple[str, str]], client) -> Brouillon:
    liste = "\n".join(f"- {cle} : {titre}" for cle, titre in backlog) or "(aucun ticket ouvert)"
    texte = (f"Tickets ouverts du backlog :\n{liste}\n\n"
             f"<demande>\nÉquipe du demandeur : {demande.equipe}\nUrgence déclarée : {demande.urgence}\n"
             f"Besoin : {demande.besoin}\nExemple concret : {demande.exemple or '(aucun)'}\n</demande>")
    r = client.messages.create(
        model=MODELE,
        max_tokens=4000,
        output_config={"effort": EFFORT, "format": {"type": "json_schema", "schema": _schema()}},
        system=CONSIGNE,
        messages=[{"role": "user", "content": texte}],
    )
    if r.stop_reason in ("refusal", "max_tokens"):
        raise RuntimeError(f"Brouillon impossible ({r.stop_reason}).")
    brouillon = Brouillon.model_validate_json(next(b.text for b in r.content if b.type == "text"))
    # Garde-fou : un doublon qui n'existe pas dans la liste est ignoré (le modèle peut se tromper de clé).
    if brouillon.doublon_de not in {cle for cle, _ in backlog}:
        brouillon.doublon_de = ""
    return brouillon


def _titre(t: str) -> dict:
    return {"type": "heading", "attrs": {"level": 3}, "content": [{"type": "text", "text": t}]}


def _para(t: str) -> dict:
    return {"type": "paragraph", "content": [{"type": "text", "text": t}]}


def _puces(lignes: list[str]) -> dict:
    return {"type": "bulletList", "content": [{"type": "listItem", "content": [_para(t)]} for t in lignes]}


def description(demande: Demande, b: Brouillon) -> dict:
    contenu = [
        _para("Brouillon préparé automatiquement par Claude à partir d'un formulaire. "
              "À valider par le Product Owner : rien n'entre dans le backlog sans lui."),
        _titre("Demande d'origine (texte exact)"),
        _para(f"Équipe : {demande.equipe} · urgence déclarée : {demande.urgence} · source : {demande.source}"),
        _para(f"Besoin : {demande.besoin}"),
    ]
    if demande.exemple:
        contenu.append(_para(f"Exemple : {demande.exemple}"))
    contenu += [
        _titre("Besoin réel (proposition)"), _para(b.besoin_reel),
        _titre("User story proposée"),
        _para(f"En tant que {b.story.en_tant_que}, je veux {b.story.je_veux}, pour {b.story.pour}."),
        _titre("Critères d'acceptation proposés"), _puces(b.criteres),
    ]
    if b.questions:
        contenu += [_titre("Questions à poser au demandeur"), _puces(b.questions)]
    contenu += [_titre("Priorité suggérée"), _para(f"{b.priorite} : {b.justification}")]
    if b.doublon_de:
        contenu += [_titre("Doublon probable"), _para(f"Proche de {b.doublon_de} : à fusionner ou à écarter.")]
    if b.alerte:
        contenu += [_titre("Alerte"), _para(b.alerte)]
    return {"type": "doc", "version": 1, "content": contenu}


def deposer(c_jira, projet: str, demande: Demande, b: Brouillon) -> str:
    etiquettes = ETIQUETTES + (["doublon-probable"] if b.doublon_de else []) + (["alerte"] if b.alerte else [])
    cle = creer(c_jira, projet, "Tâche", f"Demande : {b.resume}"[:250], description(demande, b), etiquettes)
    if b.doublon_de:
        r = c_jira.post("/rest/api/3/issueLink", json={
            "type": {"name": "Relates"}, "inwardIssue": {"key": cle}, "outwardIssue": {"key": b.doublon_de}})
        r.raise_for_status()
    return cle


def traiter(demande: Demande, c_jira, projet: str, client) -> tuple[str, Brouillon]:
    b = preparer(demande, backlog_ouvert(c_jira, projet), client)
    return deposer(c_jira, projet, demande, b), b


def lire_csv(chemin: Path) -> list[Demande]:
    """Réponses exportées d'un formulaire (Microsoft Forms, Google Forms…), une ligne par réponse.

    Colonnes attendues : equipe, besoin, exemple, urgence (les deux dernières facultatives).
    """
    import csv

    with open(chemin, newline="", encoding="utf-8-sig") as f:
        return [Demande(l["equipe"].strip(), l["besoin"].strip(), (l.get("exemple") or "").strip(),
                        (l.get("urgence") or "normale").strip(), source=f"import {chemin.name}")
                for l in csv.DictReader(f) if (l.get("besoin") or "").strip()]


def en_json(b: Brouillon) -> str:
    return json.dumps(b.model_dump(), ensure_ascii=False, indent=1)
