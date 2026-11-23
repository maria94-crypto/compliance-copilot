
from src.retrieval.hybrid_search import HybridSearchEngine


def main():
    engine = HybridSearchEngine(candidate_k=50)

    tests = [
        {
            "label": "AI Act original FR - Articles",
            "question": "Quelles sont les obligations des fournisseurs de systèmes d'IA à haut risque ?",
            "document_id": "EU_AI_ACT_FR",
            "law": "AI_ACT",
            "status": "original",
            "language": "fr",
            "content_type": "article",
        },
        {
            "label": "AI Act consolidé FR - Articles",
            "question": "Quelles sont les obligations des fournisseurs de systèmes d'IA à haut risque ?",
            "document_id": "EU_AI_ACT_FR_CURRENT",
            "law": "AI_ACT",
            "status": "consolidated",
            "language": "fr",
            "content_type": "article",
        },
        {
            "label": "RGPD officiel FR - Articles",
            "question": "Quelles sont les obligations du responsable du traitement ?",
            "document_id": "EU_GDPR_FR",
            "law": "GDPR",
            "status": "official_text",
            "language": "fr",
            "content_type": "article",
        },
        {
            "label": "AI Act original FR - Préambule",
            "question": "Pourquoi faut-il assurer la transparence des systèmes d'intelligence artificielle ?",
            "document_id": "EU_AI_ACT_FR",
            "law": "AI_ACT",
            "status": "original",
            "language": "fr",
            "content_type": "preamble",
        },
    ]

    successful_tests = 0

    for test in tests:
        print("\n" + "=" * 70)
        print(test["label"])
        print("=" * 70)

        results = engine.search(
            question=test["question"],
            top_k=5,
            document_ids=[test["document_id"]],
            languages=[test["language"]],
            laws=[test["law"]],
            content_types=[test["content_type"]],
            document_status=test["status"],
        )

        assert results, (
            f"ECHEC : aucun résultat pour {test['label']}"
        )

        for i, result in enumerate(results, start=1):
            metadata = result["metadata"]

            print(f"\n{i}. {result['chunk_id']}")
            print("Document :", result["document_id"])
            print("Loi :", metadata.get("law"))
            print("Langue :", metadata.get("language"))
            print("Statut :", metadata.get("document_status"))
            print("Type :", metadata.get("content_type"))
            print("Score RRF :", round(result["rrf_score"], 5))
            print("Texte :", result["text"][:250])

            assert result["document_id"] == test["document_id"]
            assert metadata.get("law") == test["law"]
            assert metadata.get("language") == test["language"]
            assert metadata.get("document_status") == test["status"]
            assert metadata.get("content_type") == test["content_type"]

        successful_tests += 1
        print(f"\n{test['label']} : OK")

    print("\n" + "=" * 70)
    print(
        f"TESTS DES FILTRES COMBINES : "
        f"{successful_tests}/{len(tests)} REUSSIS"
    )
    print("=" * 70)


if __name__ == "__main__":
    main()
