
from src.retrieval.hybrid_search import HybridSearchEngine


def display_results(title, results):
    print(f"\n--- {title} ---")

    for rank, result in enumerate(results, start=1):
        metadata = result["metadata"]

        print(
            f"{rank}. "
            f"Document={result['document_id']} | "
            f"Type={metadata.get('content_type')} | "
            f"Article={metadata.get('article_number')} | "
            f"Chunk={result['chunk_id']}"
        )


def main():
    engine = HybridSearchEngine(candidate_k=50)

    tests = [
        {
            "name": "Loi tunisienne",
            "question": (
                "Quelles sont les obligations du responsable du traitement "
                "concernant la protection des données personnelles ?"
            ),
            "filters": {"document_ids": ["TN_2004_63_FR"]}
        },
        {
            "name": "RGPD",
            "question": (
                "Quelles sont les obligations du responsable du traitement "
                "concernant la protection des données personnelles ?"
            ),
            "filters": {"document_ids": ["EU_GDPR_FR"]}
        },
        {
            "name": "AI Act",
            "question": (
                "Quelles sont les obligations des fournisseurs de systèmes "
                "d'intelligence artificielle à haut risque ?"
            ),
            "filters": {
                "document_ids": ["EU_AI_ACT_FR", "EU_AI_ACT_FR_CURRENT"],
                "languages": ["fr"]
            }
        }
    ]

    for test in tests:
        print("\n" + "=" * 80)
        print(test["name"])
        print("=" * 80)

        question = test["question"]
        filters = test["filters"]

        dense_results = engine.dense_engine.search(
            question,
            top_k=10,
            **filters
        )

        hybrid_results = engine.search(
            question,
            top_k=10,
            **filters
        )

        display_results("DENSE SEUL", dense_results)
        display_results("HYBRIDE (DENSE + BM25 + RRF)", hybrid_results)


if __name__ == "__main__":
    main()
