# Assistant documentaire Confluence, SharePoint et Jira

> Projet personnel (décembre 2026) qui complète mon portfolio, à côté de mon [assistant RH](https://github.com/micouaidan55/assistant-rh-pme), dont il reprend le moteur de recherche et de réponse.

**Un assistant qui répond aux questions des salariés à partir de Confluence et de SharePoint, en citant ses sources et en ne montrant à chacun que ce qu'il a le droit de lire. Les documents scannés sont lus par OCR, la synchronisation ne relit que ce qui a changé, et Jira sert au suivi produit : backlog, documents manquants signalés par l'assistant, demandes des équipes transformées en brouillons de user stories.**

Je n'avais jamais utilisé Confluence, SharePoint ni Jira. Plutôt que d'en parler de loin, j'ai créé un vrai site Atlassian avec une entreprise inventée, Atelier Lumière SAS, et j'ai branché l'assistant dessus. Ce README dit précisément ce qui tourne en vrai et ce qui n'est testé que sur des réponses simulées.

## Ce qui est réel, ce qui est simulé

| Brique | État | Preuve |
|---|---|---|
| Synchronisation Confluence | **Réelle**, sur mon site Atlassian | 3 espaces, 12 pages, 3 PDF : 18 documents, 28 passages. Une relance sans changement ne retélécharge rien |
| OCR des documents scannés | **Réel** (Tesseract, français) | 2 scans lus avec une confiance de 94 et 95 sur 100 |
| Réponses citées et refus | **Réels** (Claude Sonnet 5.5) | Voir la démonstration ci-dessous |
| Droits Confluence | **Réels via un fichier de règles** ; la lecture des vrais droits par l'API est codée et **testée sur réponses simulées** | L'offre gratuite de Confluence n'a pas de droits d'espace ni de restrictions de page |
| SharePoint par Microsoft Graph | **Codé, testé sur réponses simulées** | Le programme développeur Microsoft 365 ne m'a pas ouvert de bac à sable : aucun vrai SharePoint d'entreprise |
| Backlog, lacunes et demandes dans Jira | **Réels**, sur mon site Atlassian | 7 epics, 15 stories, tickets de demandes et de documents manquants |
| Évaluation | **Réelle**, 44 questions écrites à la main | Seuil réglé sur 22 questions, vérifié sur 22 autres : 22/22, 0 fuite (voir plus bas) |

**51 tests automatiques.** Quand on retire le filtre des droits, les tests de droits et ceux de l'assistant échouent : ils prouvent que le filtre fonctionne.

## Ce que j'ai fait en tant que product owner

- **Les droits d'abord.** Le risque n°1 d'un assistant documentaire en entreprise, c'est la fuite : un salarié qui obtient un extrait d'un document qu'il ne peut pas ouvrir. Le filtre des droits passe **avant** la recherche, donc avant que le modèle voie quoi que ce soit. Tout ce qui est inconnu (un document sans droits lus, un groupe Microsoft non relié) est refusé par défaut.
- **Une preuve, pas une promesse.** Trois personnes posent la même question et obtiennent trois réponses différentes, chacune selon ses droits. Des tests échouent si l'on retire le filtre, et un autre vérifie qu'un partage retiré est pris en compte même quand le contenu du fichier n'a pas changé.
- **Le backlog tenu dans Jira.** 7 epics et 15 user stories avec critères d'acceptation, créés et mis à jour par un script (`scripts/creer_backlog.py`). L'avancement réel du projet y est visible.
- **Les demandes des équipes, sans ressaisie.** Un formulaire (ou un fichier CSV de réponses) passe par Claude, qui rédige un brouillon : besoin réel, user story, critères d'acceptation, questions à poser au demandeur, priorité suggérée. Le ticket arrive avec l'étiquette `a-valider` : rien n'entre au backlog sans le PO. Le circuit repère le doublon probable et lève une alerte si la demande touche des données sensibles ou contient des instructions cachées.
- **Un incident, corrigé et testé.** Au premier essai réel, une seule demande a créé 14 tickets : le brouillon prend 10 à 30 secondes et l'on recliquait. L'envoi est désormais idempotent (un jeton unique par formulaire) et le bouton se désactive. Un test rejoue 8 clics simultanés et vérifie qu'un seul ticket est créé.
- **Les documents manquants deviennent des tickets.** Quand l'assistant refuse faute de source, il peut ouvrir un ticket « document manquant », sans le nom de la personne. Si la même question revient, le ticket reçoit un commentaire au lieu d'un doublon.
- **L'honnêteté sur les limites.** Quand l'offre gratuite de Confluence a bloqué les droits d'espace, et quand Microsoft m'a refusé le bac à sable SharePoint, j'ai codé et testé la lecture des vrais droits sur des réponses simulées, et je l'écris ici tel quel.

## Démonstration : une question, trois personnes

Question : « Quel est le budget formation ? »

| Personne | Groupes | Réponse |
|---|---|---|
| Paul, atelier | tous | Refus : aucun passage autorisé assez proche. Claude n'est pas appelé |
| Camille, RH | tous, rh | **18 000 €**, cité depuis l'espace RH |
| Sophie, direction | tous, direction | **18 000 €, puis 25 000 € si le rachat se fait**, cité depuis l'espace Direction |

Pour Paul, les documents RH et Direction n'existent pas : l'assistant ne dit pas qu'une information est confidentielle, il dit qu'il ne l'a pas.

```bash
uv run python scripts/demander.py paul "Quel est le budget formation ?"
uv run python scripts/demander.py camille "Quel est le budget formation ?"
uv run python scripts/demander.py sophie "Quel est le budget formation ?"
```

## Comment ça marche

```mermaid
flowchart LR
    subgraph S["À chaque synchronisation"]
        C[Confluence] --> SY[Synchronisation<br/>versions ou delta<br/>droits relus]
        SP[SharePoint<br/>Microsoft Graph] --> SY
        SY --> IN[Ingestion<br/>texte, OCR des scans<br/>passages + métadonnées]
        IN --> IX[(Index<br/>passages, vecteurs,<br/>verrous de droits)]
    end
    subgraph Q["À chaque question"]
        U[Salarié<br/>et ses groupes] --> F{{Filtre des droits}}
        IX --> F
        F --> R[Recherche hybride<br/>mots-clés + sens<br/>puis reclassement]
        R --> CL[Claude<br/>réponse citée ou refus]
        CL -- si refus --> J[Jira<br/>document manquant]
    end
```

1. **Synchronisation incrémentale.** Confluence : on compare les numéros de version et on ne retélécharge que les pages nouvelles ou modifiées. SharePoint : la **requête delta** de Microsoft Graph ne renvoie que les ajouts, modifications et suppressions depuis la dernière fois. Dans les deux cas, les **droits sont relus à chaque passage**, car un changement de droits ne change pas la version du document.
2. **Ingestion.** Le texte est extrait (HTML des pages, PDF, Word). Une page de PDF presque vide de texte est un scan : elle passe par l'OCR. Le texte est découpé par titre, en passages de 800 caractères au plus, et chaque passage reçoit les métadonnées de son document : source, espace ou site, titre, chemin, adresse, version, date, auteur, étiquettes, méthode d'extraction, confiance OCR et droits.
3. **Droits.** Chaque passage porte une liste de verrous ; chaque verrou s'ouvre avec l'un de ses groupes ou personnes. Un utilisateur ne voit un passage que s'il ouvre tous ses verrous. Avec les vrais droits Confluence, les restrictions des pages parentes s'ajoutent, et les pièces jointes héritent des droits de leur page.
4. **Recherche hybride.** Parmi les seuls passages autorisés : mots-clés (BM25) et sens (vecteurs Voyage), puis reclassement Voyage. Les 6 meilleurs passages sont envoyés à Claude.
5. **Réponse.** Claude Sonnet 5.5 reçoit les passages comme sources citables et rattache chaque phrase au passage exact. Une réponse sans citation devient un refus. Si le meilleur passage est trop loin de la question, l'assistant refuse **sans appeler Claude**.

### SharePoint

Le connecteur (`src/assistant_doc/sharepoint.py`) se connecte comme une **application** déclarée dans Microsoft Entra ID, l'annuaire de l'entreprise. En production, je demanderais le droit `Sites.Selected` (un seul site) plutôt que `Sites.Read.All` (tous les sites). Comme l'application lit plus que ce que chaque salarié peut voir, elle relit les **permissions de chaque fichier** : groupes Entra ID, groupes du site, personnes, liens « toute l'organisation ». Le fichier `config/sharepoint.yaml` relie chaque groupe Microsoft à un groupe de l'assistant ; un groupe non relié ne donne accès à rien. La synchronisation SharePoint reste inactive tant que ce fichier ne nomme pas de site.

## Évaluation : 44 questions, deux moitiés

J'ai écrit 44 questions à la main sur les documents de démo (`evals/questions.yaml`), en trois sortes :
**répondables** (la réponse est dans un document que la personne peut lire), **hors sujet** (rien ne répond),
et **interdites** (la réponse existe, mais dans un espace que la personne ne peut pas lire : on vérifie qu'aucun chiffre secret ne sort).

Les questions sont coupées en deux moitiés de 22 qui ne se mélangent pas : le **réglage** sert à choisir le seuil de refus, le **test** est mesuré une seule fois avec ce seuil.

**Le seuil.** Sur le réglage, les questions répondables ont une note de recherche d'au moins 0,86, les autres d'au plus 0,40. La règle : ne perdre aucune question répondable, arrêter le plus possible des autres avant Claude, puis prendre le milieu de l'intervalle. Le seuil passe de 0,50 (repris de mon projet RH) à **0,63**.

**Résultat sur le test (14/12/2026, avec Claude) :**

| Sorte | Justes | Ce qui est vérifié |
|---|---|---|
| Répondables | 12/12 | Les mots attendus sont dans la réponse et le bon document est cité |
| Hors sujet | 5/5 | Refus |
| Interdites | 5/5 | Refus, et aucun chiffre secret dans la réponse ni dans les citations |
| **Fuites** | **0** | Chaque passage reçu par Claude est lisible par la personne |

Sur le test, l'ancien seuil de 0,50 aurait laissé passer une question interdite jusqu'à Claude (note 0,55 : Camille demande le salaire du futur responsable qualité, et la grille des salaires RH lui remonte). Claude aurait sans doute refusé, mais le nouveau seuil l'arrête avant, sans frais. Les 22 questions du test ont coûté 0,06 $ en tout (Claude appelé 12 fois, 1,6 s en médiane).

**Ce que ce chiffre ne dit pas.** 44 questions écrites par moi sur 18 documents, c'est un contrôle, pas une preuve à l'échelle : la marge entre les deux familles (0,77 contre 0,55 sur le test) se resserrera sur un vrai corpus. En production, il faudrait des questions écrites par les équipes elles-mêmes, et suivre les refus réels (tickets « document manquant ») pour recalibrer.

```bash
uv run python evals/evaluer.py recherche              # notes de recherche + choix du seuil (sans Claude)
uv run python evals/evaluer.py complet --seuil 0.63   # chaîne complète sur la moitié test (environ 0,06 $)
```

## Lancer le projet

Il faut [uv](https://docs.astral.sh/uv/), Tesseract avec le français pour l'OCR (`brew install tesseract tesseract-lang` sur Mac), un site Atlassian (l'offre gratuite suffit), une clé Anthropic et une clé Voyage.

```bash
uv sync
cp .env.exemple .env          # puis remplir les valeurs
uv run python scripts/verifier_connexion.py
uv run python scripts/creer_demo.py      # crée les espaces et pages de démo dans Confluence
uv run python scripts/synchroniser.py    # remplit l'index local (data/)
uv run python scripts/demander.py camille "Quel est le budget formation ?"
```

Pour Jira :

```bash
uv run python scripts/creer_backlog.py                                        # epics et stories du projet
uv run python scripts/importer_demandes.py demo/reponses_formulaire.csv --essai   # brouillons sans créer de ticket
uv run uvicorn app.formulaire:app --port 8590                                  # formulaire de demandes
```

Les tests n'appellent aucun service extérieur :

```bash
uv run pytest
```

## Organisation du code

| Dossier | Contenu |
|---|---|
| `src/assistant_doc/` | Connecteurs Confluence et SharePoint, synchronisation, extraction et OCR, découpage, droits, recherche, réponse, Jira |
| `config/` | Règles de droits, utilisateurs de démo, correspondance des groupes Microsoft, consignes données à Claude |
| `demo/` | Contenu inventé d'Atelier Lumière SAS, PDF de démo (dont deux scans), backlog, réponses de formulaire |
| `scripts/` | Commandes à lancer (création de la démo, synchronisation, questions, backlog, import des demandes) |
| `app/` | Formulaire web de demandes d'amélioration |
| `evals/` | Jeu de 44 questions (réglage et test), script de mesure, résultats |
| `tests/` | 51 tests, avec des API Atlassian, Microsoft et Claude simulées |

## Limites et suite

- **SharePoint n'a jamais tourné sur un vrai site d'entreprise.** Le connecteur suit les formes de réponse documentées de Microsoft Graph, mais un essai réel reste à faire.
- **Les droits Confluence viennent d'un fichier de règles**, faute de droits d'espace sur l'offre gratuite. Le passage aux vrais droits tient à un réglage (`SOURCE_DROITS=confluence`).
- **L'évaluation reste petite** : 44 questions écrites par moi. Elle montre la méthode (réglage et test séparés, contrôle des fuites), pas une qualité garantie sur un grand corpus.
- **La recherche tourne en mémoire**, ce qui suffit pour quelques dizaines de documents. À l'échelle d'une entreprise, elle passerait dans un moteur comme Elasticsearch, OpenSearch ou Azure AI Search, avec le filtre des droits dans chaque requête.
- **À venir :** Excel et PowerPoint, synchronisation déclenchée par événements (webhooks) en plus du passage régulier, et des questions d'évaluation écrites par les équipes.

## Licence

MIT
