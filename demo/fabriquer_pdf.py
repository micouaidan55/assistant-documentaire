"""Fabrique les pièces jointes de la démo dans demo/pieces_jointes/ :

- un PDF « numérique » (le texte est dedans, on l'extrait directement) ;
- deux PDF « scannés » (une simple image de page : il faut l'OCR pour lire le texte).

Les scans sont volontairement imparfaits (page un peu penchée, grain, gris)
pour ressembler à une feuille passée au photocopieur.

Lance : uv run --group demo python demo/fabriquer_pdf.py
"""

import random
from pathlib import Path

from fpdf import FPDF
from PIL import Image, ImageDraw, ImageFilter, ImageFont

DOSSIER = Path(__file__).parent / "pieces_jointes"
POLICE = "/System/Library/Fonts/Supplemental/Times New Roman.ttf"
POLICE_PDF = "/System/Library/Fonts/Supplemental/Arial.ttf"

CHARTE = ("Charte informatique d'Atelier Lumière", [
    "Version du 2 novembre 2026. Document inventé pour une démonstration.",
    "1. En télétravail, la connexion au réseau de l'entreprise passe obligatoirement par le VPN.",
    "2. Les clés USB personnelles sont interdites sur les postes de l'atelier et des bureaux.",
    "3. Un message suspect (hameçonnage) se signale au support informatique par le bouton "
    "« Signaler » de la messagerie, sans cliquer sur aucun lien.",
    "4. Un ordinateur perdu ou volé se déclare au support dans l'heure, même un week-end.",
    "5. Les fichiers de travail sont enregistrés dans l'espace partagé de l'équipe, jamais seulement "
    "sur le poste : le poste n'est pas sauvegardé.",
])

INCENDIE = ("CONSIGNES EN CAS D'INCENDIE", [
    "Atelier Lumière SAS - affiché à chaque étage (document inventé)",
    "",
    "1. Donner l'alerte : déclencher le boîtier rouge le plus proche.",
    "2. Évacuer sans courir par l'escalier, jamais par le monte-charge.",
    "3. Point de rassemblement : parking nord, devant le portail.",
    "4. Les serre-files de chaque étage vérifient que personne ne reste.",
    "5. Ne jamais revenir chercher ses affaires.",
    "",
    "Un exercice d'évacuation a lieu deux fois par an, en avril et en octobre.",
    "Responsable sécurité : le chef d'atelier.",
])

PARTICIPATION = ("ACCORD DE PARTICIPATION - EXTRAIT SIGNÉ", [
    "Atelier Lumière SAS (document inventé)",
    "",
    "Au titre de l'exercice 2026, la réserve spéciale de",
    "participation est répartie à parts égales entre les",
    "salariés présents au moins trois mois dans l'année.",
    "",
    "Montant pour un salarié à temps plein : 1 150 euros.",
    "Les sommes sont versées au plus tard le 31 mai 2027",
    "ou placées sur le plan d'épargne d'entreprise, au",
    "choix du salarié.",
    "",
    "Fait à Lyon, le 12 décembre 2026.     Signatures",
])


def pdf_numerique(titre: str, lignes: list[str], chemin: Path) -> None:
    pdf = FPDF()
    pdf.add_page()
    pdf.add_font("Arial", fname=POLICE_PDF)
    pdf.set_font("Arial", size=16)
    pdf.multi_cell(0, 10, titre)
    pdf.set_font("Arial", size=11)
    for ligne in lignes:
        pdf.ln(3)
        pdf.multi_cell(0, 6, ligne)
    pdf.output(str(chemin))


def pdf_scanne(titre: str, lignes: list[str], chemin: Path, graine: int) -> None:
    hasard = random.Random(graine)
    page = Image.new("L", (1240, 1754), 250)  # A4 à 150 points par pouce
    dessin = ImageDraw.Draw(page)
    dessin.text((110, 140), titre, fill=20, font=ImageFont.truetype(POLICE, 44))
    police = ImageFont.truetype(POLICE, 32)
    for i, ligne in enumerate(lignes):
        dessin.text((110, 240 + i * 52), ligne, fill=35, font=police)
    page = page.rotate(hasard.uniform(-1.2, 1.2), fillcolor=235, resample=Image.Resampling.BICUBIC)
    pixels = page.load()
    for _ in range(25000):  # grain du photocopieur
        x, y = hasard.randrange(page.width), hasard.randrange(page.height)
        pixels[x, y] = hasard.randrange(150, 255)
    page = page.filter(ImageFilter.GaussianBlur(0.6))
    page.save(chemin, "PDF", resolution=150)


if __name__ == "__main__":
    DOSSIER.mkdir(exist_ok=True)
    pdf_numerique(*CHARTE, DOSSIER / "charte-informatique.pdf")
    pdf_scanne(*INCENDIE, DOSSIER / "consignes-incendie-scan.pdf", graine=1)
    pdf_scanne(*PARTICIPATION, DOSSIER / "accord-participation-scan.pdf", graine=2)
    for f in sorted(DOSSIER.glob("*.pdf")):
        print(f"{f.name} : {f.stat().st_size // 1024} Ko")
