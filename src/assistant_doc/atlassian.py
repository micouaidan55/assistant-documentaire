"""Connexion à Atlassian Cloud (Confluence et Jira) avec l'adresse mail et le jeton API du .env."""

import os

import httpx
from dotenv import load_dotenv


class ConfigManquante(Exception):
    pass


def client_atlassian() -> httpx.Client:
    load_dotenv()
    site = os.getenv("ATLASSIAN_SITE", "").rstrip("/")
    email = os.getenv("ATLASSIAN_EMAIL", "").strip()
    jeton = os.getenv("ATLASSIAN_API_TOKEN", "").strip()
    if not (site and email and jeton):
        raise ConfigManquante("Remplis ATLASSIAN_SITE, ATLASSIAN_EMAIL et ATLASSIAN_API_TOKEN dans .env")
    return httpx.Client(
        base_url=site,
        auth=(email, jeton),
        timeout=30,
        headers={"Accept": "application/json"},
    )
