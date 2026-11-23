
import json
import sys
import re
from pathlib import Path
from collections import defaultdict

# Permet d'importer les fonctions du script principal
sys.path.insert(0, str(Path(__file__).resolve().parent))

from article_extractor import (
    get_article_match,
    is_valid_article_heading,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
INPUT_DIR = PROJECT_ROOT / "data" / "processed" / "cleaned"

DOCUMENTS = [
    "EU_AI_ACT_EN",
    "EU_AI_ACT_EN_CURRENT",
    "EU_GDPR_EN",
    "TN_2004_63_FR",
]


def inspect_document(document_id):

    path = INPUT_DIR / f"{document_id}.json"

    with open(path, "r", encoding="utf-8") as file:
        document = json.load(file)

    is_tunisian = document.get("country") == "TN"

    accepted = defaultdict(list)
    rejected = []

    for page in document["pages"]:

        page_number = page["page_number"]
        lines = page["text"].splitlines()

        for index, line in enumerate(lines):

            match = get_article_match(line, is_tunisian)

            if not match:
                continue

            number = match["number"]

            context = {
                "page": page_number,
                "line_index": index,
                "line": line.strip(),
                "previous": (
                    lines[index - 1].strip()
                    if index > 0 else ""
                ),
                "next": (
                    lines[index + 1].strip()
                    if index + 1 < len(lines) else ""
                ),
            }

            valid = is_valid_article_heading(
                lines,
                index,
                match,
                is_tunisian
            )

            if valid:
                accepted[number].append(context)
            else:
                rejected.append({
                    "number": number,
                    **context
                })

    print("\n" + "=" * 75)
    print(f"DOCUMENT : {document_id}")
    print("=" * 75)

    print(f"Nombre de candidats acceptés : {sum(len(v) for v in accepted.values())}")
    print(f"Nombre de numéros uniques : {len(accepted)}")
    print(f"Candidats rejetés : {len(rejected)}")

    # Afficher les doublons
    duplicates = {
        number: occurrences
        for number, occurrences in accepted.items()
        if len(occurrences) > 1
    }

    print("\n--- DOUBLONS ACCEPTÉS ---")

    if not duplicates:
        print("Aucun doublon.")

    for number, occurrences in duplicates.items():

        print(f"\nArticle {number} : {len(occurrences)} occurrences")

        for item in occurrences:

            print(
                f"\nPage {item['page']} | Ligne {item['line_index']}"
            )
            print(f"Avant : {item['previous']}")
            print(f"Candidat : {item['line']}")
            print(f"Après : {item['next']}")

    # Pour la loi tunisienne, afficher les candidats rejetés
    if is_tunisian:

        print("\n--- CANDIDATS TUNISIENS REJETÉS ---")

        for item in rejected:

            print(
                f"\nPage {item['page']} | Article {item['number']}"
            )
            print(f"Avant : {item['previous']}")
            print(f"Candidat : {item['line']}")
            print(f"Après : {item['next']}")

        print("\n--- NUMÉROS UNIQUES ACCEPTÉS ---")

        print(", ".join(sorted(
            accepted.keys(),
            key=lambda x: (
                int(re.match(r"\d+", x).group())
                if re.match(r"\d+", x) else 999,
                x
            )
        )))


def main():

    for document_id in DOCUMENTS:
        inspect_document(document_id)


if __name__ == "__main__":
    main()
