"""Contenu inventé de la démo : Atelier Lumière SAS, fabricant de luminaires à Lyon.

Trois espaces Confluence, chacun lisible par un public différent. Certaines
questions ont une réponse dans plusieurs espaces : c'est ce qui permet de
prouver que l'assistant ne montre à chacun que ce qu'il a le droit de lire.
"""

ESPACES = [
    {
        "cle": "TOUS",
        "nom": "Atelier Lumière - Tous",
        "description": "Informations pour toute l'entreprise (démo inventée).",
        "pages": [
            {
                "titre": "Règlement intérieur : horaires et absences",
                "etiquettes": ["rh", "reglement"],
                "pieces_jointes": ["consignes-incendie-scan.pdf"],
                "corps": """
<h2>Horaires</h2>
<p>L'atelier est ouvert de 8 h à 17 h du lundi au vendredi. Les bureaux suivent un horaire variable : présence obligatoire de 10 h à 12 h et de 14 h à 16 h.</p>
<h2>Absences</h2>
<p>Toute absence imprévue doit être signalée à son responsable avant 9 h 30. Un arrêt de travail doit être transmis aux ressources humaines sous 48 heures.</p>
""",
            },
            {
                "titre": "Télétravail",
                "etiquettes": ["rh", "teletravail"],
                "corps": """
<p>Les salariés des bureaux peuvent télétravailler <strong>deux jours par semaine</strong>, après accord de leur responsable. Le télétravail n'est pas ouvert aux postes de l'atelier de fabrication.</p>
<p>Une indemnité forfaitaire de 20 euros par mois couvre les frais d'internet et d'électricité. Le matériel (ordinateur portable, écran) est prêté par l'entreprise.</p>
""",
            },
            {
                "titre": "Notes de frais",
                "etiquettes": ["finance", "frais"],
                "corps": """
<p>Les frais de déplacement professionnel sont remboursés sur justificatif, dans les plafonds suivants :</p>
<ul>
<li>repas : 20 euros par repas ;</li>
<li>hôtel : 110 euros par nuit à Paris, 90 euros ailleurs ;</li>
<li>train : seconde classe, première classe au-delà de 3 heures de trajet.</li>
</ul>
<p>La note de frais est déposée avant le 5 du mois suivant. Au-delà de trois mois, les frais ne sont plus remboursés.</p>
""",
            },
            {
                "titre": "Poser ses congés",
                "etiquettes": ["rh", "conges"],
                "corps": """
<p>Les congés payés se demandent dans l'outil de planning au moins un mois à l'avance pour une absence d'une semaine ou plus, et une semaine à l'avance pour un ou deux jours.</p>
<p>L'atelier ferme trois semaines en août (du 1er au 21 août en 2027) : ces jours sont pris sur les congés payés.</p>
""",
            },
            {
                "titre": "Accueil des nouveaux arrivants",
                "etiquettes": ["rh", "accueil"],
                "pieces_jointes": ["charte-informatique.pdf"],
                "corps": """
<p>Le premier jour, le nouvel arrivant est accueilli par son responsable à 9 h. Il reçoit son badge, son ordinateur et une visite de l'atelier avec le responsable sécurité.</p>
<p>Un parrain ou une marraine l'accompagne pendant sa période d'essai. Un point est fait à un mois et à trois mois.</p>
""",
            },
        ],
    },
    {
        "cle": "RH",
        "nom": "Atelier Lumière - Ressources humaines",
        "description": "Espace réservé au service RH (démo inventée).",
        "pages": [
            {
                "titre": "Grille des salaires 2027",
                "etiquettes": ["rh", "salaires", "confidentiel"],
                "pieces_jointes": ["accord-participation-scan.pdf"],
                "corps": """
<table>
<tr><th>Poste</th><th>Salaire brut mensuel à l'embauche</th></tr>
<tr><td>Opérateur d'atelier</td><td>2 050 euros</td></tr>
<tr><td>Technicien de fabrication</td><td>2 450 euros</td></tr>
<tr><td>Chargé de clientèle</td><td>2 300 euros</td></tr>
<tr><td>Responsable d'équipe</td><td>3 100 euros</td></tr>
</table>
<p>Les salaires sont revus chaque année en mars, après les entretiens annuels.</p>
""",
            },
            {
                "titre": "Procédure de licenciement",
                "etiquettes": ["rh", "licenciement", "confidentiel"],
                "corps": """
<p>Avant tout licenciement, le service RH vérifie le motif avec l'avocat de l'entreprise. La convocation à l'entretien préalable est envoyée par lettre recommandée, au moins cinq jours ouvrables avant l'entretien.</p>
<p>La lettre de licenciement ne peut pas être envoyée moins de deux jours ouvrables après l'entretien. Le responsable RH tient le dossier ; aucune information n'est donnée à l'équipe avant la notification.</p>
""",
            },
            {
                "titre": "Budget formation 2027",
                "etiquettes": ["rh", "formation"],
                "corps": """
<p>Le budget formation 2027 est de <strong>18 000 euros</strong>. La priorité va à la sécurité en atelier (habilitations électriques) et à la formation des responsables d'équipe au management.</p>
<p>Chaque demande est validée par le responsable puis par les RH. Les demandes sont à envoyer avant le 31 janvier.</p>
""",
            },
            {
                "titre": "Calendrier des entretiens annuels",
                "etiquettes": ["rh", "entretiens"],
                "corps": """
<p>Les entretiens annuels ont lieu du 15 janvier au 28 février. Chaque responsable remplit le compte rendu dans l'outil RH sous huit jours.</p>
<p>L'entretien professionnel (évolution, formation) a lieu tous les deux ans, en même temps que l'entretien annuel.</p>
""",
            },
        ],
    },
    {
        "cle": "DIR",
        "nom": "Atelier Lumière - Direction",
        "description": "Espace réservé au comité de direction (démo inventée).",
        "pages": [
            {
                "titre": "Budget 2027",
                "etiquettes": ["direction", "budget", "confidentiel"],
                "corps": """
<p>Chiffre d'affaires visé en 2027 : 4,2 millions d'euros, soit 8 % de plus qu'en 2026. La marge brute visée est de 41 %.</p>
<p>Investissements prévus : une nouvelle machine de découpe laser (180 000 euros) au deuxième trimestre. Le budget formation est porté à 18 000 euros, puis à <strong>25 000 euros</strong> si le rachat se fait.</p>
""",
            },
            {
                "titre": "Projet Héliotrope (rachat)",
                "etiquettes": ["direction", "rachat", "confidentiel"],
                "corps": """
<p>Le projet Héliotrope est le rachat d'un petit atelier de verrerie de 12 salariés près de Villeurbanne. Prix envisagé : 1,1 million d'euros.</p>
<p>Le projet est strictement confidentiel jusqu'à la signature, prévue en juin 2027. Les salariés seront informés après l'avis du comité social et économique.</p>
""",
            },
            {
                "titre": "Plan de recrutement 2027",
                "etiquettes": ["direction", "recrutement"],
                "corps": """
<p>Six recrutements sont prévus en 2027 : trois techniciens de fabrication, un chargé de clientèle, un acheteur et un responsable qualité.</p>
<p>Le responsable qualité sera recruté au-dessus de la grille, autour de 3 600 euros brut par mois.</p>
""",
            },
        ],
    },
]
