import json
from pathlib import Path

ARTICLES_DIR = Path("data/processed/articles")

DOCUMENTS = [
    "TN_2004_63_FR",
    "EU_GDPR_FR",
    "EU_GDPR_EN",
    "EU_AI_ACT_FR",
    "EU_AI_ACT_FR_CURRENT",
    "EU_AI_ACT_EN",
    "EU_AI_ACT_EN_CURRENT",
]


def inspect_document(document_id):
    file_path = ARTICLES_DIR / f"{document_id}.json"

    with open(file_path, "r", encoding="utf-8") as file:
        document = json.load(file)

    articles = document["articles"]

    print("\n" + "=" * 70)
    print(f"DOCUMENT : {document_id}")
    print("=" * 70)

    print("Nombre d'articles :", len(articles))

    if not articles:
        print("Aucun article trouvé.")
        return

    indexes = sorted(set([
        0,
        len(articles) // 2,
        len(articles) - 1
    ]))

    for index in indexes:
        article = articles[index]

        print("\n" + "-" * 60)
        print(f"ARTICLE À LA POSITION {index + 1}")
        print("-" * 60)

        for key, value in article.items():
            if key != "text":
                print(f"{key} : {value}")

        text = article.get("text", "")

        print("\nDébut du texte :")
        print(text[:800])

        print("\nFin du texte :")
        print(text[-400:])

    # Articles qui traversent plusieurs pages
    multi_page = [
        article for article in articles
        if article.get("start_page") != article.get("end_page")
    ]

    print("\nArticles répartis sur plusieurs pages :")
    print(len(multi_page))

    for article in multi_page[:5]:
        print(
            article.get("article_number"),
            "| Pages :",
            article.get("start_page"),
            "->",
            article.get("end_page")
        )


def main():
    for document_id in DOCUMENTS:
        inspect_document(document_id)


if __name__ == "__main__":
    main()