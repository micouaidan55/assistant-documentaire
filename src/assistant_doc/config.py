"""Lecture des fichiers de config/ et du .env."""

import os
from pathlib import Path

import yaml
from dotenv import load_dotenv

from .modeles import Utilisateur

RACINE = Path(__file__).resolve().parents[2]
CONFIG = RACINE / "config"
CHEMIN_INDEX = RACINE / "data" / "index.json"
CHEMIN_VECTEURS = RACINE / "data" / "vecteurs.npz"
ESPACES_SUIVIS = ["TOUS", "RH", "DIR"]
PROJET_JIRA = "SCRUM"  # projet Jira « Équipe RH »


def lire_yaml(nom: str) -> dict:
    return yaml.safe_load((CONFIG / nom).read_text())


def mode_droits() -> str:
    load_dotenv(RACINE / ".env")
    return os.getenv("SOURCE_DROITS", "fichier")


def utilisateurs() -> dict[str, Utilisateur]:
    return {
        ident: Utilisateur(ident, u["nom"], frozenset(u["groupes"]), u.get("compte"))
        for ident, u in lire_yaml("utilisateurs.yaml")["utilisateurs"].items()
    }
