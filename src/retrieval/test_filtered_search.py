
from src.retrieval.search_engine import QdrantLegalSearchEngine


def display_results(title, results):

    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)

    if not results:
        print("Aucun résultat.")
        return

    for i, result in enumerate(results, start=1):

        metadata = result["metadata"]

        print(f"\nRésultat {i}")
        print("Score :", round(result["score"], 4))
        print("Document :", result["document_id"])
        print("Langue :", metadata["language"])
        print("Type :", metadata["content_type"])
        print("Article :", metadata.get("article_number"))
        print("Extrait :", result["text"][:300])


def main():

    engine = QdrantLegalSearchEngine()

    # Test 1 : Loi tunisienne uniquement
    results = engine.search(
        "Quelles sont les règles relatives au traitement des données personnelles ?",
        top_k=5,
        document_ids=["TN_2004_63_FR"]
    )
    display_results("LOI TUNISIENNE UNIQUEMENT", results)

    # Test 2 : RGPD français uniquement
    results = engine.search(
        "Quelles sont les obligations du responsable du traitement ?",
        top_k=5,
        document_ids=["EU_GDPR_FR"]
    )
    display_results("RGPD FRANÇAIS UNIQUEMENT", results)

    # Test 3 : AI Act français uniquement
    results = engine.search(
        "Quelles sont les obligations applicables aux systèmes d'intelligence artificielle à haut risque ?",
        top_k=5,
        document_ids=[
            "EU_AI_ACT_FR",
            "EU_AI_ACT_FR_CURRENT"
        ],
        languages=["fr"]
    )
    display_results("AI ACT FRANÇAIS UNIQUEMENT", results)

    # Test 4 : GDPR anglais uniquement
    results = engine.search(
        "What are the obligations of the data controller under the GDPR?",
        top_k=5,
        document_ids=["EU_GDPR_EN"]
    )
    display_results("GDPR ANGLAIS UNIQUEMENT", results)

    # Test 5 : Question arabe, recherche multilingue sans filtre
    results = engine.search(
        "ما هي الالتزامات المتعلقة بحماية البيانات الشخصية ومعالجتها؟",
        top_k=5
    )
    display_results("RECHERCHE MULTILINGUE EN ARABE", results)


if __name__ == "__main__":
    main()

