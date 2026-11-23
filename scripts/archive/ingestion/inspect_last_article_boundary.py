
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
INPUT_DIR = PROJECT_ROOT / "data" / "processed" / "cleaned"

DOCUMENTS = {
    "EU_AI_ACT_FR": 123,
    "EU_AI_ACT_EN": 123,
    "EU_AI_ACT_FR_CURRENT": 127,
    "EU_AI_ACT_EN_CURRENT": 127,
}


def inspect_document(document_id, last_article_page):
    path = INPUT_DIR / f"{document_id}.json"

    with open(path, "r", encoding="utf-8") as file:
        document = json.load(file)

    print("\n" + "=" * 80)
    print("DOCUMENT :", document_id)
    print("=" * 80)

    for page in document["pages"]:
        if page["page_number"] == last_article_page:
            lines = page["text"].splitlines()

            article_index = None

            for index, line in enumerate(lines):
                if line.strip().lower() in [
                    "article 113",
                    "article 113.",
                ]:
                    article_index = index
                    break

            if article_index is not None:
                print(f"\nPage {last_article_page} :")
                print("\n".join(lines[article_index:]))
            else:
                print("Article 113 non trouvé sur cette page.")

            break


def main():
    for document_id, page_number in DOCUMENTS.items():
        inspect_document(document_id, page_number)


if __name__ == "__main__":
    main()
