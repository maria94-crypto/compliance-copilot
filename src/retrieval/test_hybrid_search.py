
from src.retrieval.hybrid_search import HybridSearchEngine


def display_results(title, results):
    print(f"\n{'=' * 75}")
    print(title)
    print("=" * 75)

    for rank, result in enumerate(results, start=1):
        metadata = result["metadata"]

        print(f"\nRang : {rank}")
        print(f"Document : {result['document_id']}")
        print(f"Type : {metadata.get('content_type')}")
        print(f"Article : {metadata.get('article_number')}")
        print(f"Score RRF : {result['rrf_score']:.5f}")
        print(f"Rang Dense : {result.get('dense_rank')}")
        print(f"Rang BM25 : {result.get('bm25_rank')}")
        print(f"Extrait : {result['text'][:350]}...")


def main():
    engine = HybridSearchEngine(candidate_k=30, rrf_k=60)

    tests = [
        {
            "name": "Loi tunisienne 2004-63",
            "question": "Quelles sont les obligations du responsable du traitement concernant la protection des données personnelles ?",
            "filters": {"document_ids": ["TN_2004_63_FR"]}
        },
        {
            "name": "RGPD français",
            "question": "Quelles sont les obligations du responsable du traitement concernant la protection des données personnelles ?",
            "filters": {"document_ids": ["EU_GDPR_FR"]}
        },
        {
            "name": "AI Act français",
            "question": "Quelles sont les obligations des fournisseurs de systèmes d'intelligence artificielle à haut risque ?",
            "filters": {
                "document_ids": ["EU_AI_ACT_FR", "EU_AI_ACT_FR_CURRENT"],
                "languages": ["fr"]
            }
        },
        {
            "name": "Recherche par numéro d'article",
            "question": "Article 24 RGPD responsabilité du responsable du traitement",
            "filters": {"document_ids": ["EU_GDPR_FR"]}
        },
        {
            "name": "Recherche multilingue en arabe",
            "question": "ما هي التزامات المسؤول عن معالجة البيانات الشخصية؟",
            "filters": {}
        }
    ]

    for test in tests:
        results = engine.search(
            question=test["question"],
            top_k=5,
            **test["filters"]
        )

        display_results(test["name"], results)


if __name__ == "__main__":
    main()
