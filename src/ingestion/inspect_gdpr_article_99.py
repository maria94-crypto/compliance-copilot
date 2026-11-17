import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
ARTICLES_DIR = BASE_DIR / "data" / "processed" / "articles"

DOCUMENTS = ["EU_GDPR_FR", "EU_GDPR_EN"]

for document_id in DOCUMENTS:
    path = ARTICLES_DIR / f"{document_id}.json"

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    article_99 = data["articles"][-1]

    print("\n" + "=" * 65)
    print("DOCUMENT :", document_id)
    print("=" * 65)

    print("\n--- ARTICLE 99 ---")
    print(json.dumps(article_99, ensure_ascii=False, indent=2))

    print("\n--- DOCUMENT CLOSING ---")
    print(data.get("document_closing"))

    article_text = json.dumps(article_99, ensure_ascii=False).lower()

    if (
        "binding in its entirety" in article_text
        or "obligatoire dans tous ses éléments" in article_text
    ):
        print("\nERREUR : LA FORMULE DE CLÔTURE EST DANS L'ARTICLE 99")
    else:
        print("\nOK : LA FORMULE DE CLÔTURE N'EST PAS DANS L'ARTICLE 99")