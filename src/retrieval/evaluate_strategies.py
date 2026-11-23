import argparse

from src.retrieval.adaptive_retriever import AdaptiveRetriever
from src.retrieval.evaluate_retrieval import (
    load_ground_truth,
    get_expected_articles,
    get_retrieved_articles
)


def evaluate(results, question_data, top_k):
    expected = get_expected_articles(question_data)
    retrieved = get_retrieved_articles(results)[:top_k]

    relevant = expected.intersection(set(retrieved))

    recall = len(relevant) / len(expected) if expected else 0.0

    mrr = 0.0
    for rank, article in enumerate(retrieved, start=1):
        if article in expected:
            mrr = 1.0 / rank
            break

    return {
        "recall": recall,
        "mrr": mrr,
        "found": len(relevant),
        "expected": len(expected)
    }


def main():
    parser = argparse.ArgumentParser(
        description="Comparaison Dense, BM25, Hybrid et Adaptive"
    )
    parser.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args()

    questions = load_ground_truth()

    print("\n" + "=" * 75)
    print("ÉVALUATION COMPARATIVE DES STRATÉGIES DE RETRIEVAL")
    print("=" * 75)
    print("Questions :", len(questions))
    print("Recall/MRR Top-K :", args.top_k)

    adaptive = AdaptiveRetriever(candidate_k=30)
    engine = adaptive.engine

    strategies = ["Dense", "BM25", "Hybrid", "Adaptive"]
    evaluations = {name: [] for name in strategies}

    for question_data in questions:
        question = question_data["question"]
        filters = {
            "document_ids": question_data["document_ids"]
        }

        print(f"\n--- {question_data['id']} ---")

        dense = engine.dense_engine.search(
            question,
            top_k=engine.candidate_k,
            **filters
        )

        bm25 = engine._bm25_search(
            question,
            **filters
        )

        hybrid = engine.search(
            question,
            top_k=engine.candidate_k,
            **filters
        )

        adaptive_results = adaptive.search(
            question,
            top_k=engine.candidate_k,
            **filters
        )

        all_results = {
            "Dense": dense,
            "BM25": bm25,
            "Hybrid": hybrid,
            "Adaptive": adaptive_results
        }

        for name, results in all_results.items():
            metrics = evaluate(
                results,
                question_data,
                args.top_k
            )
            evaluations[name].append(metrics)

            strategy_info = ""
            if name == "Adaptive":
                strategy_info = (
                    f" | Choix: "
                    f"{results[0]['adaptive_strategy']}"
                    if results else " | Choix: aucun résultat"
                )

            print(
                f"{name:8} | "
                f"Recall@{args.top_k}: {metrics['recall']:.4f} | "
                f"MRR@{args.top_k}: {metrics['mrr']:.4f} | "
                f"Articles: {metrics['found']}/{metrics['expected']}"
                f"{strategy_info}"
            )

    print("\n" + "=" * 75)
    print("RÉSULTATS GLOBAUX")
    print("=" * 75)

    for name in strategies:
        mean_recall = sum(
            item["recall"] for item in evaluations[name]
        ) / len(evaluations[name])

        mean_mrr = sum(
            item["mrr"] for item in evaluations[name]
        ) / len(evaluations[name])

        print(
            f"{name:8} | "
            f"Mean Recall@{args.top_k}: {mean_recall:.4f} | "
            f"Mean MRR@{args.top_k}: {mean_mrr:.4f}"
        )

    adaptive_choices = {}
    for item in evaluations["Adaptive"]:
        pass

    print("=" * 75)


if __name__ == "__main__":
    main()
