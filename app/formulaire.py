"""Formulaire web « Proposer une amélioration » : chaque envoi devient un ticket Jira à valider.

Lance : uv run uvicorn app.formulaire:app --port 8590   puis ouvrir http://localhost:8590
"""

import html
import secrets
import sys
import threading
from collections import OrderedDict
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "src"))

from fastapi import FastAPI, Form  # noqa: E402
from fastapi.responses import HTMLResponse  # noqa: E402
from fastapi import HTTPException  # noqa: E402

from assistant_doc.config import PROJET_JIRA  # noqa: E402
from assistant_doc.demandes import Demande, traiter  # noqa: E402

app = FastAPI(title="Demandes d'amélioration")
LONGUEUR_MAX = 2000

# Un envoi = un ticket, même si la personne reclique ou si le navigateur renvoie le formulaire.
# Chaque affichage du formulaire porte un jeton unique ; un jeton déjà reçu renvoie le même
# ticket au lieu d'en créer un autre, y compris pendant que le premier envoi est encore en cours.
# (Le serveur continue son travail même quand le navigateur abandonne la page : sans ce jeton,
# chaque clic impatient créait un ticket de plus.)
_VERROU = threading.Lock()
_ENVOIS: "OrderedDict[str, dict]" = OrderedDict()
_MAX_JETONS = 1000
ATTENTE_MAX_S = 120


def _reserver(jeton: str) -> tuple[dict, bool]:
    """(envoi, premier ?) : le premier envoi d'un jeton fait le travail, les suivants l'attendent."""
    with _VERROU:
        if jeton in _ENVOIS:
            return _ENVOIS[jeton], False
        envoi = {"fini": threading.Event(), "page": None}
        _ENVOIS[jeton] = envoi
        while len(_ENVOIS) > _MAX_JETONS:
            _ENVOIS.popitem(last=False)
        return envoi, True

STYLE = """
<style>
  :root { --encre:#1d2433; --doux:#5b6475; --trait:#d9dde5; --accent:#1f5eff; --fond:#f6f7f9; }
  * { box-sizing:border-box }
  body { margin:0; font:16px/1.5 -apple-system, "Segoe UI", sans-serif; color:var(--encre); background:var(--fond) }
  main { max-width:640px; margin:48px auto; padding:0 20px }
  h1 { font-size:24px; margin:0 0 4px } p.chapo { color:var(--doux); margin:0 0 28px }
  form, .carte { background:#fff; border:1px solid var(--trait); border-radius:10px; padding:24px }
  label { display:block; font-weight:600; margin:18px 0 6px } label:first-child { margin-top:0 }
  small { display:block; color:var(--doux); font-weight:400 }
  input, select, textarea { width:100%; font:inherit; padding:10px 12px; border:1px solid var(--trait); border-radius:8px }
  textarea { min-height:110px; resize:vertical }
  button { margin-top:22px; background:var(--accent); color:#fff; border:0; border-radius:8px; padding:11px 18px; font:inherit; font-weight:600; cursor:pointer }
  h2 { font-size:18px; margin:22px 0 6px } ul { margin:6px 0; padding-left:20px }
  .cle { font-weight:700 } .note { color:var(--doux); font-size:14px; margin-top:20px }
  a { color:var(--accent) }
</style>"""


def page(corps: str) -> HTMLResponse:
    return HTMLResponse(f"<!doctype html><html lang='fr'><head><meta charset='utf-8'>"
                        f"<meta name='viewport' content='width=device-width,initial-scale=1'>"
                        f"<title>Proposer une amélioration</title>{STYLE}</head><body><main>{corps}</main></body></html>")


@app.get("/")
def formulaire() -> HTMLResponse:
    return page("""
<h1>Proposer une amélioration</h1>
<p class="chapo">Assistant documentaire d'Atelier Lumière. Votre demande arrive chez le Product Owner,
qui la lit et décide de la suite. Ne mettez pas d'information personnelle.</p>
<form method="post" action="/envoyer" id="formulaire">
  <input type="hidden" name="jeton" value="{jeton}">
  <label for="equipe">Votre équipe</label>
  <select id="equipe" name="equipe" required>
    <option>Atelier</option><option>Bureau d'études</option><option>Service client</option>
    <option>Comptabilité</option><option>RH</option><option>Direction</option><option>Autre</option>
  </select>
  <label for="besoin">Ce qui vous manque ou vous gêne<small>Décrivez la situation, pas la solution.</small></label>
  <textarea id="besoin" name="besoin" required maxlength="2000"></textarea>
  <label for="exemple">Un exemple concret <small>Facultatif : une question que vous avez posée, un document cherché…</small></label>
  <input id="exemple" name="exemple" maxlength="500">
  <label for="urgence">À quel point cela vous bloque-t-il ?</label>
  <select id="urgence" name="urgence">
    <option value="faible">Un peu</option><option value="normale" selected>Souvent</option>
    <option value="forte">Tous les jours</option>
  </select>
  <button type="submit" id="envoyer">Envoyer ma demande</button>
  <p class="note" id="attente" hidden>Envoi en cours : la demande est lue et préparée pour le Product Owner,
  cela prend 10 à 30 secondes. Inutile de recliquer.</p>
</form>
<script>
  document.getElementById("formulaire").addEventListener("submit", () => {
    const bouton = document.getElementById("envoyer");
    bouton.disabled = true;
    bouton.textContent = "Envoi en cours…";
    document.getElementById("attente").hidden = false;
  });
</script>""".replace("{jeton}", secrets.token_urlsafe(16)))


@app.post("/envoyer")
def envoyer(equipe: str = Form(...), besoin: str = Form(...), exemple: str = Form(""),
            urgence: str = Form("normale"), jeton: str = Form("")) -> HTMLResponse:
    if not 10 <= len(jeton) <= 64:
        raise HTTPException(400, "Formulaire expiré : rechargez la page puis renvoyez votre demande.")
    envoi, premier = _reserver(jeton)
    if not premier:
        if not envoi["fini"].wait(ATTENTE_MAX_S) or envoi["page"] is None:
            return page("<h1>Demande déjà reçue</h1><p class='chapo'>Votre demande est en cours de traitement. "
                        "Inutile de la renvoyer.</p>")
        return envoi["page"]
    try:
        envoi["page"] = _traiter(equipe, besoin, exemple, urgence)
        return envoi["page"]
    except Exception:
        with _VERROU:  # en cas d'échec, le même formulaire pourra être renvoyé
            _ENVOIS.pop(jeton, None)
        raise
    finally:
        envoi["fini"].set()


def _traiter(equipe: str, besoin: str, exemple: str, urgence: str) -> HTMLResponse:
    import anthropic

    from assistant_doc.atlassian import client_atlassian

    demande = Demande(equipe[:80], besoin[:LONGUEUR_MAX], exemple[:500],
                      urgence if urgence in ("faible", "normale", "forte") else "normale")
    jira = client_atlassian()
    cle, b = traiter(demande, jira, PROJET_JIRA, anthropic.Anthropic())
    e = html.escape
    lien = f"{str(jira.base_url).rstrip('/')}/browse/{cle}"
    criteres = "".join(f"<li>{e(c)}</li>" for c in b.criteres)
    doublon = f"<p>Une demande proche existe déjà ({e(b.doublon_de)}) : le Product Owner les regardera ensemble.</p>" \
        if b.doublon_de else ""
    return page(f"""
<h1>Merci, c'est envoyé</h1>
<p class="chapo">Votre demande est enregistrée sous le numéro <span class="cle">{e(cle)}</span>.</p>
<div class="carte">
  <p><strong>Ce que nous avons compris :</strong> {e(b.besoin_reel)}</p>
  {doublon}
  <h2>Brouillon pour le Product Owner</h2>
  <p>En tant que {e(b.story.en_tant_que)}, je veux {e(b.story.je_veux)}, pour {e(b.story.pour)}.</p>
  <ul>{criteres}</ul>
  <p class="note">Ce brouillon est préparé automatiquement. Le Product Owner peut le modifier, le fusionner
  avec une autre demande ou l'écarter. <a href="{e(lien)}">Voir le ticket dans Jira</a>
  (si vous y avez accès).</p>
</div>
<p class="note"><a href="/">Envoyer une autre demande</a></p>""")
