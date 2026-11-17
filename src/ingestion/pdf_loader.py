
import json
import os
import shutil
from pathlib import Path
from io import BytesIO

import pymupdf
import pytesseract
from PIL import Image


# ==========================================
# CONFIGURATION
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

MANIFEST_PATH = PROJECT_ROOT / "data" / "document_manifest.json"
RAW_DIR = PROJECT_ROOT / "data" / "raw"
OUTPUT_DIR = (
    PROJECT_ROOT / "data" / "processed" / "extracted"
)

MIN_TEXT_LENGTH = 80

# Documents nécessitant obligatoirement l'OCR
FORCE_OCR_DOCUMENT_IDS = {
    "TN_2004_63_FR"
}

# Configuration Tesseract
tesseract_path = shutil.which("tesseract")

if not tesseract_path:
    default_path = Path(
        r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    )

    if default_path.exists():
        tesseract_path = str(default_path)

if tesseract_path:
    pytesseract.pytesseract.tesseract_cmd = tesseract_path

# Chemin des modèles linguistiques
TESSDATA_DIR = Path(
    r"C:\Program Files\Tesseract-OCR\tessdata"
)

if TESSDATA_DIR.exists():
    os.environ["TESSDATA_PREFIX"] = str(TESSDATA_DIR)


# Langues Tesseract
LANGUAGE_MAP = {
    "fr": "fra",
    "en": "eng",
    "ar": "ara"
}


# ==========================================
# DOCUMENT PATH
# ==========================================

def find_pdf(filename):

    matches = list(
        RAW_DIR.rglob(Path(filename).name)
    )

    if len(matches) == 0:
        raise FileNotFoundError(
            f"Document introuvable : {filename}"
        )

    if len(matches) > 1:
        raise ValueError(
            f"Plusieurs fichiers trouvés pour : {filename}"
        )

    return matches[0]


# ==========================================
# TEXT QUALITY CHECK
# ==========================================

def is_text_corrupted(text):

    if not text or not text.strip():
        return True

    # Caractères de contrôle inattendus
    control_chars = sum(
        1 for char in text
        if ord(char) < 32 and char not in "\n\r\t"
    )

    # Caractères de remplacement Unicode
    replacement_chars = text.count("\ufffd")

    total_chars = max(len(text), 1)

    control_ratio = control_chars / total_chars

    if control_ratio > 0.01:
        return True

    if replacement_chars > 0:
        return True

    return False


# ==========================================
# OCR
# ==========================================

def check_tesseract_language(language):

    lang = LANGUAGE_MAP.get(language.lower())

    if not lang:
        raise ValueError(
            f"Langue OCR non supportée : {language}"
        )

    available = pytesseract.get_languages(config="")

    if lang not in available:
        raise RuntimeError(
            f"Langue Tesseract '{lang}' non installée."
        )

    return lang


def extract_with_ocr(page, lang):

    # Conversion de la page PDF en image haute résolution
    pix = page.get_pixmap(
        dpi=300,
        alpha=False
    )

    image = Image.open(
        BytesIO(pix.tobytes("png"))
    )

    try:
        text = pytesseract.image_to_string(
            image,
            lang=lang
        )
    finally:
        image.close()

    return text.strip()


# ==========================================
# PDF EXTRACTION
# ==========================================

def extract_pdf(pdf_path, language, document_id):

    document = pymupdf.open(pdf_path)

    pages = []
    ocr_count = 0

    # Déterminer si le document nécessite un OCR forcé
    force_ocr = document_id in FORCE_OCR_DOCUMENT_IDS

    print(f"\nDocument : {pdf_path.name}")
    print(f"Document ID : {document_id}")
    print(f"Nombre de pages : {len(document)}")

    if force_ocr:
        print("OCR forcé activé pour ce document.")

        # Vérifier la langue une seule fois
        ocr_language = check_tesseract_language(language)

    else:
        ocr_language = None

    try:

        for page_number, page in enumerate(document):

            current_page = page_number + 1

            print(f"Traitement page {current_page}...")

            # Extraction directe avec PyMuPDF
            text = page.get_text("text").strip()

            extraction_method = "pymupdf"

            # Vérification de la qualité du texte extrait
            corrupted = is_text_corrupted(text)

            # Déterminer si l'OCR est nécessaire
            needs_ocr = (
                force_ocr
                or len(text) < MIN_TEXT_LENGTH
                or corrupted
            )

            if needs_ocr:

                print("  Utilisation de Tesseract OCR...")

                if ocr_language is None:
                    ocr_language = check_tesseract_language(
                        language
                    )

                text = extract_with_ocr(
                    page,
                    ocr_language
                )

                extraction_method = "tesseract"
                ocr_count += 1

            pages.append({
                "page_number": current_page,
                "text": text,
                "extraction_method": extraction_method,
                "character_count": len(text)
            })

    finally:
        document.close()

    return pages, ocr_count


# ==========================================
# MAIN
# ==========================================

def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        MANIFEST_PATH,
        "r",
        encoding="utf-8"
    ) as file:

        documents = json.load(file)

    for metadata in documents:

        try:

            document_id = metadata["document_id"]
            filename = metadata["filename"]
            language = metadata["language"]

            pdf_path = find_pdf(filename)

            pages, ocr_count = extract_pdf(
                pdf_path,
                language,
                document_id
            )

            result = {
                **metadata,

                "source_file": str(
                    pdf_path.relative_to(PROJECT_ROOT)
                ),

                "total_pages": len(pages),
                "ocr_pages": ocr_count,
                "extraction_status": "completed",
                "pages": pages
            }

            output_path = (
                OUTPUT_DIR / f"{document_id}.json"
            )

            with open(
                output_path,
                "w",
                encoding="utf-8"
            ) as output_file:

                json.dump(
                    result,
                    output_file,
                    ensure_ascii=False,
                    indent=4
                )

            print(
                f"\nExtraction terminée : {document_id}"
            )

            print(
                f"Pages OCR : {ocr_count}/{len(pages)}"
            )

            print(f"JSON : {output_path}")

        except Exception as error:

            print(
                f"\nErreur pour "
                f"{metadata.get('document_id', 'inconnu')} : "
                f"{error}"
            )


if __name__ == "__main__":
    main()
