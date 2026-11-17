
import json
import re
from pathlib import Path

INPUT_DIR = Path("data/processed/cleaned")

ARTICLE_PATTERN = re.compile(
    r"^\s*Article\s+"
    r"(?:premier|\d+(?:\s*(?:bis|ter|quater|quinquies)|[a-z])?)"
    r"\s*\.?\s*$",
    re.IGNORECASE
)

# Expressions qui indiquent généralement une référence
# ou la continuation d'une phrase, et non un titre.
INVALID_NEXT_LINE = re.compile(
    r"^\s*(?:"
    r"of\s+Directive|of\s+Regulation|"
    r"of\s+this\s+Article|"
    r"in\s+Article|"
    r"pursuant\s+to|"
    r"referred\s+to|"
    r"\d+\.?$|"
    r"\([a-z0-9]+\)|"
    r"section\s+[A-Z]"
    r")",
    re.IGNORECASE
)


def inspect_document(file_path):

    with open(file_path, "r", encoding="utf-8") as file:
        document = json.load(file)

    document_id = document.get("document_id")

    # On teste ici uniquement les documents anglais.
    if document.get("language") != "en":
        return

    accepted = []
    rejected = []

    pages = document.get("pages", [])

    for page in pages:
        lines = page.get("text", "").splitlines()

        for index, line in enumerate(lines):

            if not ARTICLE_PATTERN.match(line):
                continue

            # Chercher la prochaine ligne non vide.
            next_line = ""

            for following_line in lines[index + 1:]:
                if following_line.strip():
                    next_line = following_line.strip()
                    break

            candidate = {
                "number_line": line.strip(),
                "next_line": next_line,
                "page": page.get("page_number")
            }

            if not next_line:
                rejected.append(candidate)

            elif INVALID_NEXT_LINE.match(next_line):
                rejected.append(candidate)

            else:
                accepted.append(candidate)

    print("\n" + "=" * 70)
    print(f"DOCUMENT : {document_id}")
    print("=" * 70)

    print(f"Titres potentiels acceptés : {len(accepted)}")
    print(f"Détections rejetées : {len(rejected)}")

    print("\n--- TITRES ACCEPTÉS ---")

    for item in accepted:
        print(
            f"Page {item['page']} | "
            f"{item['number_line']} | "
            f"{item['next_line'][:100]}"
        )

    print("\n--- DÉTECTIONS REJETÉES ---")

    for item in rejected:
        print(
            f"Page {item['page']} | "
            f"{item['number_line']} | "
            f"Suivant : {item['next_line'][:100]}"
        )


def main():

    for file_path in sorted(INPUT_DIR.glob("*.json")):
        inspect_document(file_path)


if __name__ == "__main__":
    main()
