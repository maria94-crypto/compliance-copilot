
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
INPUT_DIR = PROJECT_ROOT / "data" / "processed" / "cleaned"

DOCUMENTS = [
    "EU_GDPR_FR",
    "EU_GDPR_EN",
    "EU_AI_ACT_FR",
    "EU_AI_ACT_EN",
    "EU_AI_ACT_FR_CURRENT",
    "EU_AI_ACT_EN_CURRENT",
]


def inspect_closing(document_id):

    path = INPUT_DIR / f"{document_id}.json"

    with open(path, "r", encoding="utf-8") as file:
        document = json.load(file)

    print("\n" + "=" * 80)
    print(document_id)
    print("=" * 80)

    pages = document["pages"]

    # Examiner les deux dernières pages du document.
    for page in pages[-2:]:

        print(f"\n--- PAGE {page['page_number']} ---")

        lines = page["text"].splitlines()

        for line in lines:
            if line.strip():
                print(line)


def main():
    for document_id in DOCUMENTS:
        inspect_closing(document_id)


if __name__ == "__main__":
    main()
