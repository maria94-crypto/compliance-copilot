
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
ARTICLES_DIR = BASE_DIR / "data" / "processed" / "articles"

CHECKS = {
    "EU_GDPR_FR": ["50", "51", "99"],
    "EU_GDPR_EN": ["50", "51", "99"],
    "TN_2004_63_FR": ["105"],
}


for document_id, article_numbers in CHECKS.items():

    path = ARTICLES_DIR / f"{document_id}.json"

    with open(path, "r", encoding="utf-8") as file:
        data = json.load(file)

    print("\n" + "=" * 70)
    print(document_id)
    print("=" * 70)

    for number in article_numbers:

        article = next(
            (
                a for a in data["articles"]
                if a["article_number_normalized"] == number
            ),
            None
        )

        if article:
            print(f"\n--- ARTICLE {number} ---")
            print(article["text"][-1000:])
        else:
            print(f"\nArticle {number} introuvable.")

    if document_id == "TN_2004_63_FR":
        print("\n--- DOCUMENT CLOSING ---")
        print(data.get("document_closing"))

