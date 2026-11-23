
from src.retrieval.hybrid_search import HybridSearchEngine


def main():

    print("\n" + "=" * 70)
    print("TEST DU HYBRID SEARCH AVEC BGE RERANKER")
    print("=" * 70)

    engine = HybridSearchEngine(
        candidate_k=30,
        rrf_k=60,
        use_reranker=True,
        reranker_batch_size=8,
        reranker_max_length=512
    )

    question = (
        "Quelles sont les obligations des fournisseurs "
        "de systèmes d'intelligence artificielle à haut risque "
        "selon l'AI Act ?"
    )

    results = engine.search(
        question=question,
        top_k=5,
        document_ids=["EU_AI_ACT_FR"],
        languages=["fr"],
        laws=["AI_ACT"],
        content_types=["article"],
        document_status="original"
    )

    print("\nQuestion :", question)
    print("\nRésultats après reranking :\n")

    for rank, result in enumerate(results, start=1):

        print("-" * 70)
        print(f"Rang : {rank}")
        print(f"Chunk : {result['chunk_id']}")
        print(f"Document : {result['document_id']}")
        print(f"Score RRF : {result['rrf_score']:.5f}")
        print(
            f"Score Reranker : "
            f"{result['reranker_score']:.5f}"
        )
        print("Texte :", result["text"][:500])

    assert len(results) > 0, "Aucun résultat retourné."

    assert all(
        result["document_id"] == "EU_AI_ACT_FR"
        for result in results
    ), "Un résultat ne respecte pas le filtre document_id."

    assert all(
        "reranker_score" in result
        for result in results
    ), "Score reranker manquant."

    print("\nTEST DU RERANKER : RÉUSSI")


if __name__ == "__main__":
    main()
