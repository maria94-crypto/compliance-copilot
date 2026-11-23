
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ARTICLES_DIR = PROJECT_ROOT / "data" / "processed" / "articles"

CHECKS = {
    "EU_GDPR_FR": ["99"],
    "EU_GDPR_EN": ["99"],
    "EU_AI_ACT_FR": ["113"],
    "EU_AI_ACT_EN": ["113"],
    "EU_AI_ACT_FR_CURRENT": ["113"],
    "EU_AI_ACT_EN_CURRENT": ["113"],
}


def inspect_document(document_id, article_numbers):
    path = ARTICLES_DIR / f"{document_id}.json"

    with open(path, "r", encoding="utf-8") as file:
        data = json.load(file)

    print("\n" + "=" * 75)
    print(document_id)
    print("=" * 75)

    for number in article_numbers:
        article = next(
            (
                item for item in data["articles"]
                if item["article_number_normalized"] == number
            ),
            None
        )

        if article is None:
            print(f"ERREUR : Article {number} introuvable")
            continue

        print(f"\n--- ARTICLE {number} ---")
        print(article["text"][-1200:])

    print("\n--- DOCUMENT CLOSING ---")
    print(data.get("document_closing"))


def main():
    for document_id, numbers in CHECKS.items():
        inspect_document(document_id, numbers)


if __name__ == "__main__":
    main()
