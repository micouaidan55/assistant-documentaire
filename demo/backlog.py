"""Backlog du projet, rangé en epics et user stories, tel qu'un Product Owner le tiendrait dans Jira.

statut : "fait", "en cours" ou "a faire". Chaque story a ses critères d'acceptation :
ce qui doit être vrai pour qu'on la considère terminée.
"""

BACKLOG = [
    ("Connecteur Confluence", [
        ("Synchroniser les espaces suivis sans tout retélécharger", "fait",
         "En tant qu'administrateur, je veux que la synchronisation ne retélécharge que ce qui a changé, "
         "pour qu'elle reste rapide et bon marché.",
         ["Une page nouvelle ou modifiée (nouvelle version) est retéléchargée et redécoupée.",
          "Une page supprimée dans Confluence disparaît de l'index à la synchro suivante.",
          "Une relance sans changement ne télécharge aucun contenu."]),
        ("Garder les métadonnées sur chaque passage", "fait",
         "En tant que salarié, je veux savoir d'où vient une réponse et de quand elle date.",
         ["Chaque passage garde espace, titre, lien, version, date, auteur et étiquettes.",
          "La réponse affiche le lien vers la page d'origine."]),
    ]),
    ("Droits de lecture", [
        ("Ne donner à chacun que les passages qu'il peut lire", "fait",
         "En tant que responsable RH, je veux qu'un salarié ne reçoive jamais un extrait d'un document RH.",
         ["Le filtre s'applique avant la recherche, donc avant Claude.",
          "Un document aux droits inconnus n'est lisible par personne.",
          "Un test prouve l'absence de fuite pour chaque mot du corpus et chaque utilisateur."]),
        ("Lire les vrais droits de Confluence", "fait",
         "En tant qu'administrateur, je veux que l'assistant suive les droits réglés dans Confluence.",
         ["Les droits de l'espace (groupes, personnes, tous les utilisateurs) sont lus par l'API.",
          "Les restrictions de page, y compris héritées des pages parentes, s'ajoutent aux droits de l'espace.",
          "Limite : testé sur des réponses simulées de l'API, l'offre gratuite n'ayant pas de droits d'espace."]),
        ("Suivre un changement de droits sans nouvelle version", "fait",
         "En tant qu'administrateur, je veux qu'un espace fermé le soit aussi dans l'assistant.",
         ["Les droits sont relus à chaque synchronisation, même pour les pages inchangées."]),
    ]),
    ("Réponse citée", [
        ("Répondre avec des citations vers la page d'origine", "fait",
         "En tant que salarié, je veux une réponse courte avec sa source, pour pouvoir vérifier.",
         ["Chaque réponse cite au moins un passage ; sinon elle devient un refus.",
          "La citation donne le titre et le lien Confluence."]),
        ("Refuser sans appeler Claude quand rien n'est assez proche", "fait",
         "En tant que responsable du budget, je veux ne pas payer d'appel quand les documents ne répondent pas.",
         ["Sous le seuil du reclasseur, l'assistant refuse sans appeler Claude."]),
        ("Calibrer le seuil de refus sur un jeu de questions", "a faire",
         "En tant que Product Owner, je veux un seuil mesuré sur ce corpus, pas repris d'un autre projet.",
         ["Un jeu de questions validé, séparé en réglage et test.",
          "Le seuil retenu maximise les refus justes sans refus à tort."]),
    ]),
    ("Ingestion et OCR", [
        ("Lire les PDF joints aux pages", "fait",
         "En tant que salarié, je veux que l'assistant connaisse aussi les PDF joints.",
         ["Le texte d'un PDF numérique est extrait directement.",
          "Une pièce jointe a les droits de sa page."]),
        ("Lire les PDF scannés par OCR", "fait",
         "En tant que salarié, je veux trouver aussi les documents papier scannés.",
         ["Une page sans texte passe par l'OCR (Tesseract, français).",
          "La confiance de l'OCR est gardée dans les métadonnées."]),
        ("Lire les fichiers Word et Excel joints", "a faire",
         "En tant que salarié, je veux trouver aussi les tableaux et notes en Word ou Excel.",
         ["Les .docx et .xlsx joints sont extraits et découpés comme les PDF."]),
    ]),
    ("Lacunes documentaires", [
        ("Ouvrir un ticket « document manquant » quand l'assistant ne sait pas", "fait",
         "En tant que responsable des documents, je veux voir ce que les salariés cherchent sans le trouver.",
         ["Un refus peut ouvrir un ticket Jira, sans le nom de la personne.",
          "Une question déjà signalée ajoute un commentaire au lieu d'un doublon."]),
    ]),
    ("SharePoint et OneDrive", [
        ("Synchroniser une bibliothèque de documents par Microsoft Graph", "en cours",
         "En tant qu'administrateur, je veux que les documents SharePoint soient aussi interrogeables.",
         ["Synchro incrémentale par requête delta de Graph.",
          "Les droits du fichier (groupes Entra ID) suivent chaque passage."]),
    ]),
    ("Démo et documentation", [
        ("README et démo de la synchronisation", "a faire",
         "En tant que recruteur, je veux comprendre le projet en deux minutes.",
         ["README avec captures et limites honnêtes.", "Une démo montre une synchro puis trois personnes."]),
        ("Fiche de questions-réponses d'entretien", "a faire",
         "En tant que candidat, je veux expliquer simplement chaque notion du projet.",
         ["Confluence, SharePoint, droits, métadonnées, fréquence de synchro, Elasticsearch."]),
    ]),
]
