
import json
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent.parent

QUESTIONS_FILE = ROOT / "data" / "benchmark" / "questions.json"
ARTICLES_DIR = ROOT / "data" / "processed" / "articles"
QRELS_FILE = ROOT / "data" / "benchmark" / "qrels.json"


def load_article_index():
    """Construit un index des articles réellement présents dans le corpus."""
    index = {}

    for file_path in ARTICLES_DIR.glob("*.json"):
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)

        document_id = data.get("document_metadata", {}).get("document_id")

        if not document_id:
            continue

        for article in data.get("articles", []):
            number = str(article.get("article_number_normalized", "")).strip()

            if number:
                index.setdefault(document_id, set()).add(number)

    return index


def main():
    with open(QUESTIONS_FILE, "r", encoding="utf-8") as file:
        benchmark = json.load(file)

    questions = benchmark["questions"]
    article_index = load_article_index()

    qrels = {}
    invalid_references = []

    for question in questions:
        question_id = question["id"]
        relevant_articles = []

        for reference in question.get("expected_articles", []):
            if ":" not in reference:
                invalid_references.append((question_id, reference, "Format invalide"))
                continue

            document_id, article_number = reference.rsplit(":", 1)
            article_number = article_number.strip()

            if document_id not in article_index:
                invalid_references.append(
                    (question_id, reference, "Document introuvable")
                )
                continue

            if article_number not in article_index[document_id]:
                invalid_references.append(
                    (question_id, reference, "Article introuvable")
                )
                continue

            relevant_articles.append({
                "document_id": document_id,
                "article_number": article_number,
                "relevance": 1
            })

        qrels[question_id] = relevant_articles

    if invalid_references:
        print("\nERREURS : certaines références ne correspondent pas au corpus.\n")

        for question_id, reference, reason in invalid_references:
            print(f"- {question_id} | {reference} | {reason}")

        print(f"\nTotal des références invalides : {len(invalid_references)}")
        print("qrels.json n'a pas été généré.")
        return

    result = {
        "benchmark_name": benchmark.get("benchmark_name"),
        "version": benchmark.get("version"),
        "description": "Jugements de pertinence pour l'évaluation du retrieval juridique.",
        "metric_unit": "document_id + article_number_normalized",
        "relevance_scale": {
            "0": "Non pertinent",
            "1": "Pertinent"
        },
        "total_questions": len(questions),
        "qrels": qrels
    }

    QRELS_FILE.parent.mkdir(parents=True, exist_ok=True)

    with open(QRELS_FILE, "w", encoding="utf-8") as file:
        json.dump(result, file, ensure_ascii=False, indent=2)

    total_relevant = sum(len(items) for items in qrels.values())
    category_counts = Counter(q["category"] for q in questions)

    print("\nBenchmark vérifié et qrels généré.")
    print(f"Questions : {len(questions)}")
    print(f"Références pertinentes : {total_relevant}")
    print(f"Documents indexés : {len(article_index)}")
    print("\nRépartition des questions :")

    for category, count in sorted(category_counts.items()):
        print(f"- {category}: {count}")

    print(f"\nFichier créé : {QRELS_FILE}")


if __name__ == "__main__":
    main()
