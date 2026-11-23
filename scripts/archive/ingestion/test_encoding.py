
from pathlib import Path
import fitz
import string

# Localiser le PDF
BASE_DIR = Path(__file__).resolve().parents[2]
pdf_files = list((BASE_DIR / "data" / "raw").rglob("Loi_63_fr_2004.pdf"))

if not pdf_files:
    raise FileNotFoundError("Le fichier Loi_63_fr_2004.pdf est introuvable.")

pdf_path = pdf_files[0]

# Ouvrir le PDF et extraire la première page
document = fitz.open(pdf_path)
text = document[0].get_text("text")

# Décaler les lettres majuscules de 3 positions vers l'arrière
alphabet = string.ascii_uppercase
decoded_alphabet = alphabet[-3:] + alphabet[:-3]

translation = str.maketrans(alphabet, decoded_alphabet)

# Corriger également quelques caractères accentués identifiés
special_chars = {
    "p": "é",
    "j": "à",
    "q": "è",
    "r": "ê",
    "°": "œ"
}

translation.update(str.maketrans(special_chars))

corrected_text = text.translate(translation)

print("\n========== TEXTE ORIGINAL ==========\n")
print(text[:1500])

print("\n========== TEXTE CORRIGÉ (TEST) ==========\n")
print(corrected_text[:1500])


document.close()
