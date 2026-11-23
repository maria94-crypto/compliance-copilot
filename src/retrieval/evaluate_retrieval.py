
import argparse
import json
import re
import unicodedata
from pathlib import Path

from src.retrieval.hybrid_search import HybridSearchEngine


PROJECT_ROOT = Path(__file__).resolve().parents[2]
GROUND_TRUTH_PATH = (
    PROJECT_ROOT / "src" / "retrieval" / "ground_truth.json"
)


def normalize_article_number(value):
    """Normalise le numéro d'article pour comparer les références."""
    if value is None:
        return None

    value = unicodedata.normalize("NFKC", str(value))
    value = value.casefold().strip()
    value = re.sub(r"^article\s*", "", value)
    value = re.sub(r"\s+", "", value)

    return value or None


def article_key(document_id, article_number):
    """Identifie un article de manière unique."""
    normalized = normalize_article_number(article_number)

    if not document_id or not normalized:
        return None

    return (document_id, normalized)


def load_ground_truth():
    with open(GROUND_TRUTH_PATH, "r", encoding="utf-8") as file:
        data = json.load(file)

    return data["questions"]


def get_expected_articles(question_data):
    expected = set()

    for reference in question_data["expected_articles"]:
        document_id, article_number = reference.rsplit(":", 1)

        key = article_key(document_id, article_number)

        if key:
            expected.add(key)

    return expected


def get_retrieved_articles(results):
    """Conserve les articles uniques dans leur ordre d'apparition."""
    retrieved = []
    seen = set()

    for result in results:
        metadata = result.get("metadata") or {}

        if metadata.get("content_type") != "article":
            continue

        key = article_key(
            result.get("document_id"),
            metadata.get("article_number")
        )

        if key and key not in seen:
            seen.add(key)
            retrieved.append(key)

    return retrieved


def evaluate_question(engine, question_data, top_k=5):
    expected = get_expected_articles(question_data)

    results = engine.search(
    question_data["question"],
    top_k=engine.candidate_k,
    document_ids=question_data["document_ids"]
    )
    if question_data["id"] in ["TN01", "TN02"]:
        print("\n--- DÉTAIL DES CHUNKS RÉCUPÉRÉS ---")

    for i, item in enumerate(results[:20], 1):
        metadata = item.get("metadata", {})

        print(
            f"Rang {i} | "
            f"Article: {metadata.get('article_number')} | "
            f"Titre: {metadata.get('article_title')} | "
            f"Score: {item.get('score', 'N/A')}"
        )

    retrieved = get_retrieved_articles(results)[:top_k]

    relevant = expected.intersection(set(retrieved))

    recall = (
        len(relevant) / len(expected)
        if expected else 0.0
    )

    reciprocal_rank = 0.0

    for rank, article in enumerate(retrieved, start=1):
        if article in expected:
            reciprocal_rank = 1.0 / rank
            break

    return {
        "id": question_data["id"],
        "recall": recall,
        "mrr": reciprocal_rank,
        "expected": len(expected),
        "found": len(relevant),
        "retrieved": retrieved,
        "missing": expected - set(retrieved)
    }


def main():
    parser = argparse.ArgumentParser(
        description="Évaluation du moteur RAG Compliance Copilot"
    )

    parser.add_argument(
        "--reranker",
        action="store_true",
        help="Active le BGE Reranker (coûteux en CPU)"
    )

    parser.add_argument(
        "--top-k",
        type=int,
        default=5
    )

    args = parser.parse_args()

    questions = load_ground_truth()

    print("\n" + "=" * 65)
    print("ÉVALUATION DU MOTEUR RAG")
    print("=" * 65)
    print("Questions :", len(questions))
    print("Top-K :", args.top_k)
    print("Reranker :", "Activé" if args.reranker else "Désactivé")

    engine = HybridSearchEngine(
        candidate_k=30,
        use_reranker=args.reranker
    )

    evaluations = []

    for question in questions:
        print(f"\nÉvaluation {question['id']}...")

        result = evaluate_question(
            engine,
            question,
            top_k=args.top_k
        )

        evaluations.append(result)

        print(
            f"Recall@{args.top_k}: {result['recall']:.4f} | "
            f"MRR@{args.top_k}: {result['mrr']:.4f} | "
            f"Articles trouvés: {result['found']}/{result['expected']}"
        )
        print(
    "Articles récupérés :",
    ", ".join(
        f"{doc}:{article}"
        for doc, article in result["retrieved"]
    ) or "Aucun"
)

        if result["missing"]:
            missing = [
                f"{doc}:{article}"
                for doc, article in sorted(result["missing"])
            ]
            print("Articles manquants :", ", ".join(missing))

    mean_recall = sum(
        item["recall"] for item in evaluations
    ) / len(evaluations)

    mean_mrr = sum(
        item["mrr"] for item in evaluations
    ) / len(evaluations)

    print("\n" + "=" * 65)
    print("RÉSULTATS GLOBAUX")
    print("=" * 65)
    print(f"Mean Recall@{args.top_k}: {mean_recall:.4f}")
    print(f"Mean MRR@{args.top_k}:    {mean_mrr:.4f}")
    print("=" * 65)


if __name__ == "__main__":
    main()
