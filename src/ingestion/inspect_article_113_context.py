
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
INPUT_DIR = PROJECT_ROOT / "data" / "processed" / "cleaned"

DOCUMENTS = [
    "EU_AI_ACT_FR",
    "EU_AI_ACT_EN",
    "EU_AI_ACT_FR_CURRENT",
    "EU_AI_ACT_EN_CURRENT",
]


def inspect_article_113(document_id):
    path = INPUT_DIR / f"{document_id}.json"

    with open(path, "r", encoding="utf-8") as file:
        document = json.load(file)

    print("\n" + "=" * 80)
    print(document_id)
    print("=" * 80)

    for page in document["pages"]:
        lines = page["text"].splitlines()

        for index, line in enumerate(lines):
            if line.strip() in ("Article 113", "Article 113."):
                print(f"\n--- PAGE {page['page_number']} ---")

                # Afficher la suite du document pour comprendre
                # la fin de l'article et les éléments qui suivent.
                for next_line in lines[index:]:
                    if next_line.strip():
                        print(next_line)

                return

    print("Article 113 non trouvé.")


def main():
    for document_id in DOCUMENTS:
        inspect_article_113(document_id)


if __name__ == "__main__":
    main()
