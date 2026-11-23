
import json
import re
from pathlib import Path

INPUT_DIR = Path("data/processed/cleaned")

# Titres autonomes : GDPR et AI Act
EU_ARTICLE_PATTERN = re.compile(
    r"^\s*Article\s+"
    r"(?:premier|\d+(?:\s*(?:bis|ter|quater|quinquies)|[a-z])?)"
    r"\s*\.?\s*$",
    re.IGNORECASE
)

# Titres de la loi tunisienne
TN_ARTICLE_PATTERN = re.compile(
    r"^\s*(?:Art\.?\s*\d+|Article\s+premier)"
    r"\s*\.?\s*(?:[-–—].*)?$",
    re.IGNORECASE
)


def inspect_document(file_path):

    with open(file_path, "r", encoding="utf-8") as file:
        document = json.load(file)

    document_id = document.get("document_id", file_path.stem)

    print("\n" + "=" * 70)
    print(f"DOCUMENT : {document_id}")
    print("=" * 70)

    pages = document.get("pages", [])
    matches = []

    for page in pages:

        page_number = page.get("page_number")
        text = page.get("text", "")

        for line in text.splitlines():

            line = line.strip()

            if document_id.startswith("TN_"):
                is_heading = TN_ARTICLE_PATTERN.match(line)
            else:
                is_heading = EU_ARTICLE_PATTERN.match(line)

            if is_heading:
                matches.append({
                    "page": page_number,
                    "heading": line
                })

    for match in matches:
        print(
            f"Page {match['page']} : "
            f"{match['heading']}"
        )

    print(f"\nTitres détectés : {len(matches)}")

    return matches


def main():

    print("=" * 70)
    print("STRICT ARTICLE HEADING INSPECTION")
    print("=" * 70)

    files = sorted(INPUT_DIR.glob("*.json"))

    if not files:
        print("Aucun fichier JSON trouvé.")
        return

    for file_path in files:
        inspect_document(file_path)

    print("\n" + "=" * 70)
    print("INSPECTION TERMINÉE")
    print("=" * 70)


if __name__ == "__main__":
    main()
