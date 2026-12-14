"""Mesure l'assistant sur le jeu evals/questions.yaml.

Lance :
  uv run python evals/evaluer.py recherche   (sans Claude, quelques centimes de Voyage : notes de recherche
                                              des 44 questions, puis choix du seuil sur la moitié « reglage »)
  uv run python evals/evaluer.py complet --seuil 0.42   (avec Claude, sur la moitié « test » seulement)

Les résultats sont écrits dans evals/resultats/.
"""

import json
import sys
import time
from dataclasses import asdict
from pathlib import Path

import yaml

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "src"))

from assistant_doc import assistant as A  # noqa: E402
from assistant_doc.config import utilisateurs  # noqa: E402
from assistant_doc.evaluation import (Recherche, bilan_seuil, charger_jeu, choisir_seuil,  # noqa: E402
                                      document_trouve, noter_reponse)
from assistant_doc.recherche import chercher_hybride  # noqa: E402

RESULTATS = RACINE / "evals" / "resultats"
jeu = charger_jeu(yaml.safe_load((RACINE / "evals" / "questions.yaml").read_text()))
gens = utilisateurs()


def recherche():
    a = A.charger_assistant()
    sortie = {}
    for moitie, qs in jeu.items():
        for q in qs:
            notes = chercher_hybride(a.index, a.vecteurs, gens[q.qui], q.question, a.vectoriseur, a.reclasseur)
            sortie[q.id] = {"meilleure_note": max((n for _, n in notes), default=0.0),
                            "titres": [p.titre for p, _ in notes],
                            "espaces": sorted({p.espace for p, _ in notes})}
    RESULTATS.mkdir(exist_ok=True)
    (RESULTATS / "recherche.json").write_text(json.dumps(sortie, ensure_ascii=False, indent=1))

    rech = {i: Recherche(r["meilleure_note"], r["titres"]) for i, r in sortie.items()}
    seuil, _ = choisir_seuil(jeu["reglage"], rech)
    print(f"{'id':4} {'qui':8} {'sorte':9} note   document trouvé")
    for moitie, qs in jeu.items():
        print(f"--- {moitie}")
        for q in qs:
            r = rech[q.id]
            doc = ("oui" if document_trouve(q, r) else "NON") if q.sorte == "repond" else ""
            print(f"{q.id:4} {q.qui:8} {q.sorte:9} {r.meilleure_note:.2f}   {doc}")
    print(f"\nSeuil choisi sur le réglage : {seuil:.2f} (ancien : {A.SEUIL_REFUS})")
    for moitie, qs in jeu.items():
        for s in (A.SEUIL_REFUS, seuil):
            b = bilan_seuil(qs, rech, s)
            print(f"  {moitie:8} seuil {s:.2f} : réponses gardées {b.repond_gardees}/{b.repond_total}, "
                  f"sans-réponse arrêtées avant Claude {b.refus_filtres}/{b.refus_total}")


def complet(seuil: float):
    A.SEUIL_REFUS = seuil
    a = A.charger_assistant()
    lignes, cout, duree = [], 0.0, []
    for q in jeu["test"]:
        u = gens[q.qui]
        r = a.repondre(u, q.question)
        v = noter_reponse(q, r.texte, r.refus, [c.titre for c in r.citations], [c.texte_cite for c in r.citations])
        # Contrôle structurel : chaque passage reçu par Claude doit être lisible par la personne.
        from assistant_doc.droits import peut_lire
        interdits = [p.titre for p, _ in r.passages if not peut_lire(u, p.acces)]
        if interdits:
            v.ok, v.raisons = False, v.raisons + [f"FUITE : passage interdit reçu ({interdits})"]
        cout += r.cout_usd
        duree.append(r.duree_s)
        lignes.append({**asdict(v), "qui": q.qui, "sorte": q.sorte, "question": q.question,
                       "reponse": r.texte, "claude": r.appel_claude, "cout_usd": r.cout_usd})
        print(f"{q.id} {'OK ' if v.ok else 'RATÉ'} {q.sorte:9} {'; '.join(v.raisons)}")
        time.sleep(0.3)
    RESULTATS.mkdir(exist_ok=True)
    (RESULTATS / "complet_test.json").write_text(json.dumps(lignes, ensure_ascii=False, indent=1))
    par_sorte = {}
    for l in lignes:
        ok, n = par_sorte.get(l["sorte"], (0, 0))
        par_sorte[l["sorte"]] = (ok + l["ok"], n + 1)
    fuites = sum(any("FUITE" in r for r in l["raisons"]) for l in lignes)
    duree.sort()
    print(f"\nSeuil {seuil:.2f} · {sum(l['ok'] for l in lignes)}/{len(lignes)} justes · "
          + " · ".join(f"{s} {ok}/{n}" for s, (ok, n) in par_sorte.items())
          + f" · fuites {fuites} · Claude appelé {sum(l['claude'] for l in lignes)} fois"
          + f" · coût {cout:.3f} $ · durée médiane {duree[len(duree)//2]:.1f} s")


if __name__ == "__main__":
    if sys.argv[1:2] == ["recherche"]:
        recherche()
    elif sys.argv[1:2] == ["complet"] and "--seuil" in sys.argv:
        complet(float(sys.argv[sys.argv.index("--seuil") + 1]))
    else:
        sys.exit(__doc__)
