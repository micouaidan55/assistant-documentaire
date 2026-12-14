# Évaluation

- `questions.yaml` : les 44 questions (22 de réglage, 22 de test).
- `evaluer.py recherche` : notes de recherche des 44 questions, sans Claude, et choix du seuil sur le réglage.
- `evaluer.py complet --seuil 0.63` : chaîne complète avec Claude sur la moitié test.
- `resultats/` : sorties de la dernière mesure (14/12/2026 : 22/22 justes, 0 fuite, 0,06 $).

La logique de notation est dans `src/assistant_doc/evaluation.py`, testée dans `tests/test_evaluation.py`.
