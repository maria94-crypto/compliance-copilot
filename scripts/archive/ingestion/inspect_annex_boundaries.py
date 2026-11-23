
import json
import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
INPUT_DIR = PROJECT_ROOT / "data" / "processed" / "cleaned"

DOCUMENTS = [
    "EU_AI_ACT_FR",
    "EU_AI_ACT_EN",
    "EU_AI_ACT_FR_CURRENT",
    "EU_AI_ACT_EN_CURRENT",
]

ANNEX_PATTERN = re.compile(
    r"^\s*(?:ANNEXE?|ANNEXES|ANNEXES?)"
    r"(?:\s+[IVXLCDM]+)?\s*$",
    re.IGNORECASE
)


def inspect_document(document_id):
    path = INPUT_DIR / f"{document_id}.json"

    with open(path, "r", encoding="utf-8") as file:
        document = json.load(file)

    print("\n" + "=" * 75)
    print("DOCUMENT :", document_id)
    print("=" * 75)

    found = False

    for page in document["pages"]:
        lines = page["text"].splitlines()

        for index, line in enumerate(lines):
            if ANNEX_PATTERN.match(line):
                found = True

                print(f"\nPage : {page['page_number']}")
                print("Titre :", repr(line.strip()))
                print("\nContexte :")

                for context_line in lines[max(0, index - 5):index + 8]:
                    print(context_line)

                print("-" * 50)

    if not found:
        print("Aucun titre d'annexe isolé détecté.")


def main():
    for document_id in DOCUMENTS:
        inspect_document(document_id)


if __name__ == "__main__":
    main()
