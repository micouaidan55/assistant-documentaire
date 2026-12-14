"""Calcul des droits de lecture et contrôle d'accès.

Règle d'or : on refuse par défaut. Un document dont on ne connaît pas les
droits (liste vide) n'est lisible par personne.
"""

from collections.abc import Callable, Iterable

from .modeles import Acces, Utilisateur

# Dans l'API Confluence, « tous les utilisateurs du site » s'appelle ALL_LICENSED_USERS.
TOUS = "tous"


def peut_lire(utilisateur: Utilisateur, acces: Acces) -> bool:
    if not acces:
        return False
    cles = utilisateur.cles()
    return all(verrou & cles for verrou in acces)


def acces_depuis_fichier(cle_espace: str, config: dict) -> Acces:
    """Droits décrits dans config/droits.yaml (offre gratuite)."""
    groupes = config.get("espaces", {}).get(cle_espace)
    return [frozenset(groupes)] if groupes else []


def acces_depuis_permissions_espace(
    permissions: Iterable[dict], nom_du_groupe: Callable[[str], str]
) -> Acces:
    """Droits réels d'un espace, à partir de GET /wiki/api/v2/spaces/{id}/permissions.

    On ne garde que l'opération « read » sur l'espace : c'est elle qui donne le droit de voir.
    """
    cles: set[str] = set()
    for p in permissions:
        op = p.get("operation", {})
        if op.get("key") != "read" or op.get("targetType") != "space":
            continue
        principal = p.get("principal", {})
        genre, ident = principal.get("type"), principal.get("id")
        if genre == "access-class" and ident == "ALL_LICENSED_USERS":
            cles.add(TOUS)
        elif genre == "group":
            cles.add(nom_du_groupe(ident))
        elif genre == "user":
            cles.add(f"user:{ident}")
        # ALL_PRODUCT_ADMINS et les applications : volontairement ignorés,
        # l'assistant ne sert pas les administrateurs du site.
    return [frozenset(cles)] if cles else []


def verrou_restriction_page(restriction_lecture: dict) -> frozenset[str] | None:
    """Restriction de lecture d'une page (offres payantes).

    À partir de GET /wiki/rest/api/content/{id}/restriction/byOperation/read.
    Renvoie None si la page n'est pas restreinte.
    """
    restrictions = restriction_lecture.get("restrictions", {})
    groupes = restrictions.get("group", {}).get("results", [])
    personnes = restrictions.get("user", {}).get("results", [])
    cles = {g["name"] for g in groupes} | {f"user:{u['accountId']}" for u in personnes}
    return frozenset(cles) if cles else None
