
from src.retrieval.hybrid_search import HybridSearchEngine

engine = HybridSearchEngine(candidate_k=50)

tests = [
    (
        "AI Act original FR",
        "EU_AI_ACT_FR",
        "original",
        "AI_ACT",
        "Quelles sont les obligations des fournisseurs de systèmes d'intelligence artificielle à haut risque ?"
    ),
    (
        "AI Act consolidé FR",
        "EU_AI_ACT_FR_CURRENT",
        "consolidated",
        "AI_ACT",
        "Quelles sont les obligations des fournisseurs de systèmes d'intelligence artificielle à haut risque ?"
    ),
    (
        "RGPD officiel FR",
        "EU_GDPR_FR",
        "official_text",
        "GDPR",
        "Quelles sont les obligations du responsable du traitement des données personnelles ?"
    ),
]

for label, document_id, status, law, question in tests:

    print("\n" + "=" * 65)
    print(label)
    print("=" * 65)

    results = engine.search(
        question,
        top_k=5,
        document_ids=[document_id],
        languages=["fr"],
        laws=[law],
        document_status=status
    )

    # Un résultat vide doit faire échouer le test.
    assert results, f"ECHEC : aucun résultat pour {label}"

    for i, result in enumerate(results, start=1):
        metadata = result["metadata"]

        print(f"\n{i}. {result['chunk_id']}")
        print("Statut :", metadata.get("document_status"))
        print("Loi :", metadata.get("law"))
        print("Date publication :", metadata.get("publication_date"))
        print("Date consolidation :", metadata.get("consolidated_date"))
        print("Score RRF :", round(result["rrf_score"], 5))
        print("Texte :", result["text"][:350])

    assert all(
        r["metadata"]["document_status"] == status
        for r in results
    ), f"Statut incorrect pour {label}"

    assert all(
        r["document_id"] == document_id
        for r in results
    ), f"Document incorrect pour {label}"

    assert all(
        r["metadata"].get("law") == law
        for r in results
    ), f"Loi incorrecte pour {label}"

    print(f"\n{label} : OK")

print("\nTEST DU FILTRE DES VERSIONS : RÉUSSI")
