
import json
import re
import unicodedata
from pathlib import Path


# ==========================================
# CONFIGURATION
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_DIR = (
    PROJECT_ROOT / "data" / "processed" / "extracted"
)

OUTPUT_DIR = (
    PROJECT_ROOT / "data" / "processed" / "cleaned"
)


# ==========================================
# TEXT CLEANING
# ==========================================

def normalize_unicode(text):
    """
    Normaliser les caractères Unicode sans modifier
    le sens du texte.
    """

    text = unicodedata.normalize("NFC", text)

    # Supprimer le BOM et les caractères invisibles
    text = text.replace("\ufeff", "")
    text = text.replace("\u200b", "")

    # Supprimer les espaces conditionnels invisibles
    text = text.replace("\u00ad", "")

    return text


def normalize_spaces(text):
    """
    Normaliser les espaces à l'intérieur de chaque ligne.
    """

    cleaned_lines = []

    for line in text.splitlines():

        # Remplacer les espaces insécables
        line = line.replace("\u00a0", " ")

        # Remplacer les tabulations
        line = line.replace("\t", " ")

        # Réduire les espaces multiples
        line = re.sub(r"[ ]{2,}", " ", line)

        # Supprimer les espaces au début et à la fin
        line = line.strip()

        cleaned_lines.append(line)

    return "\n".join(cleaned_lines)


def normalize_line_breaks(text):
    """
    Nettoyer les retours à la ligne excessifs
    sans supprimer les séparations des paragraphes.
    """

    # Normaliser les différents types de retours à la ligne
    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")

    # Réduire les lignes vides excessives
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text


def clean_text(text):
    """
    Fonction principale de nettoyage.
    """

    if not isinstance(text, str):
        return ""

    # 1. Normalisation Unicode
    text = normalize_unicode(text)

    # 2. Normalisation des espaces
    text = normalize_spaces(text)

    # 3. Normalisation des retours à la ligne
    text = normalize_line_breaks(text)

    # 4. Nettoyage des extrémités
    text = text.strip()

    return text


# ==========================================
# DOCUMENT CLEANING
# ==========================================

def clean_document(input_path):

    with open(
        input_path,
        "r",
        encoding="utf-8"
    ) as file:

        document = json.load(file)

    cleaned_pages = []

    for page in document.get("pages", []):

        original_text = page.get("text", "")

        cleaned_content = clean_text(original_text)

        cleaned_page = {
            **page,
            "text": cleaned_content,
            "character_count": len(cleaned_content)
        }

        cleaned_pages.append(cleaned_page)

    # Conserver toutes les métadonnées originales
    cleaned_document = {
        **document,
        "pages": cleaned_pages,
        "cleaning_status": "completed",
        "cleaning_version": "1.0"
    }

    return cleaned_document


# ==========================================
# MAIN
# ==========================================

def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    json_files = sorted(
        INPUT_DIR.glob("*.json")
    )

    if not json_files:
        print("Aucun fichier JSON trouvé dans extracted/.")
        return

    print("=" * 60)
    print("TEXT CLEANING - COMPLIANCE COPILOT")
    print("=" * 60)

    successful = 0

    for input_path in json_files:

        try:

            print(f"\nTraitement : {input_path.name}")

            cleaned_document = clean_document(input_path)

            output_path = (
                OUTPUT_DIR / input_path.name
            )

            with open(
                output_path,
                "w",
                encoding="utf-8"
            ) as file:

                json.dump(
                    cleaned_document,
                    file,
                    ensure_ascii=False,
                    indent=4
                )

            original_chars = sum(
                page.get("character_count", 0)
                for page in json.load(
                    open(input_path, encoding="utf-8")
                ).get("pages", [])
            )

            cleaned_chars = sum(
                page["character_count"]
                for page in cleaned_document["pages"]
            )

            print("  Pages :", len(cleaned_document["pages"]))
            print("  Caractères avant :", original_chars)
            print("  Caractères après :", cleaned_chars)
            print("  JSON :", output_path)

            successful += 1

        except Exception as error:

            print(f"  ERREUR : {error}")

    print("\n" + "=" * 60)
    print("RÉSULTAT FINAL")
    print("=" * 60)

    print("Documents trouvés :", len(json_files))
    print("Documents nettoyés :", successful)
    print("Documents en erreur :", len(json_files) - successful)


if __name__ == "__main__":
    main()
