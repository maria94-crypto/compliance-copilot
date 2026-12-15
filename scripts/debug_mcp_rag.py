
import sys
import traceback
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.generation.rag_pipeline import RAGPipeline
from src.generation.ollama_generator import OllamaGenerator


def main():
    print("Initialisation du pipeline RAG...", flush=True)

    pipeline = RAGPipeline(generator=OllamaGenerator())

    print("Pipeline initialisé.", flush=True)

    tests = [
        {
            "name": "COMPARISON",
            "question": (
                "Compare les obligations de sécurité des données "
                "personnelles dans la loi tunisienne 2004-63, "
                "le RGPD et l'AI Act."
            ),
            "laws": [
                "Loi organique 2004-63",
                "GDPR",
                "AI_ACT",
            ],
        },
        {
            "name": "CLAUSE COMPLIANCE",
            "question": (
                "Analyse cette clause : les données personnelles "
                "peuvent être conservées indéfiniment et partagées "
                "avec des partenaires sans information préalable. "
                "Identifie les risques et cite les articles applicables."
            ),
            "laws": [
                "TN_2004_63",
                "GDPR",
            ],
        },
    ]

    for test in tests:
        print("\n" + "=" * 60, flush=True)
        print("TEST :", test["name"], flush=True)
        print("=" * 60, flush=True)

        try:
            result = pipeline.answer(
                question=test["question"],
                languages=["fr"],
                laws=test["laws"],
            )

            print("STATUS:", result.get("status"), flush=True)
            print("RÉSULTAT:", result, flush=True)

        except Exception:
            print("ERREUR DÉTECTÉE :", flush=True)
            traceback.print_exc()


if __name__ == "__main__":
    main()
