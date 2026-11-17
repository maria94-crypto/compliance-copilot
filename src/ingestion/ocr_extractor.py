
from pathlib import Path

import fitz
import pytesseract
from PIL import Image
from pytesseract import Output

import os
import pytesseract

pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)

os.environ["TESSDATA_PREFIX"] = (
    r"C:\Program Files\Tesseract-OCR\tessdata"
)
# Chemin racine du projet
BASE_DIR = Path(__file__).resolve().parents[2]

# Chemin du PDF original
PDF_PATH = (
    BASE_DIR
    / "data"
    / "raw"
    / "tunisia"
    / "Loi_63_fr_2004.pdf"
)

# Dossier de destination
OUTPUT_DIR = BASE_DIR / "data" / "processed"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_PATH = OUTPUT_DIR / "loi_2004_63_ocr.txt"


# Si Windows ne trouve pas automatiquement Tesseract,
# décommente la ligne suivante et vérifie son emplacement.
# pytesseract.pytesseract.tesseract_cmd = (
#     r"C:\Program Files\Tesseract-OCR\tesseract.exe"
# )


def extract_text_from_pdf(pdf_path):

    document = fitz.open(pdf_path)
    extracted_pages = []

    print(f"Document : {pdf_path.name}")
    print(f"Nombre de pages : {len(document)}")

    for page_number, page in enumerate(document, start=1):

        print(f"Traitement de la page {page_number}...")

        # Convertir la page PDF en image haute résolution
        pix = page.get_pixmap(dpi=300)

        image = Image.frombytes(
            "RGB",
            [pix.width, pix.height],
            pix.samples
        )

        # Reconnaissance OCR en français
        text = pytesseract.image_to_string(
            image,
            lang="fra"
        )

        extracted_pages.append(
            f"\n\n===== PAGE {page_number} =====\n\n{text}"
        )

    document.close()

    return "\n".join(extracted_pages)


def main():

    if not PDF_PATH.exists():
        print(f"PDF introuvable : {PDF_PATH}")
        return

    text = extract_text_from_pdf(PDF_PATH)

    # Enregistrer le texte en UTF-8
    OUTPUT_PATH.write_text(text, encoding="utf-8")

    print("\nExtraction terminée !")
    print(f"Fichier enregistré : {OUTPUT_PATH}")
    print("\nAperçu du texte :")
    print(text[:2000])



if __name__ == "__main__":
    main()
