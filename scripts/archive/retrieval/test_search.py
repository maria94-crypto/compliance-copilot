
from src.retrieval.search_engine import QdrantLegalSearchEngine

TEST_QUESTIONS = [
    ("TEST 1 - Loi tunisienne FR",
     "Quelles sont les règles relatives au traitement des données personnelles selon la loi tunisienne ?"),

    ("TEST 2 - RGPD FR",
     "Quelles sont les obligations du responsable du traitement selon le RGPD ?"),

    ("TEST 3 - AI Act FR",
     "Quelles sont les obligations applicables aux systèmes d'intelligence artificielle à haut risque ?"),

    ("TEST 4 - GDPR EN",
     "What are the obligations of the data controller under the GDPR?"),

    ("TEST 5 - Protection des données AR",
     "ما هي الالتزامات المتعلقة بحماية البيانات الشخصية ومعالجتها؟")
]


def main():

    engine = QdrantLegalSearchEngine()

    for name, question in TEST_QUESTIONS:

        print("\n" + "#" * 70)
        print(name)
        print("QUESTION :", question)
        print("#" * 70)

        results = engine.search(question, top_k=3)

        for rank, result in enumerate(results, start=1):

            print(f"\nRésultat {rank}")
            print("Score :", round(result["score"], 4))
            print("Document :", result["document_id"])
            print("Loi :", result["metadata"]["law"])
            print("Langue :", result["metadata"]["language"])
            print("Type :", result["metadata"]["content_type"])
            print("Article :", result["metadata"].get("article_number"))


if __name__ == "__main__":
    main()

