
import sys
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from qdrant_client import QdrantClient
from src.retrieval.hybrid_search import HybridSearchEngine

QUESTIONS_FILE = PROJECT_ROOT / "data/benchmark/questions.jsonl"
QRELS_FILE = PROJECT_ROOT / "data/benchmark/qrels.json"
RESULTS_FILE = PROJECT_ROOT / "data/benchmark/retrieval_results.json"

COLLECTION_NAME = "compliance_legal_chunks"


def load_questions():
    questions = {}
    with open(QUESTIONS_FILE, encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            questions[row["query_id"]] = row
    return questions


def load_qdrant_points():
    client = QdrantClient(url="http://localhost:6333")
    points = {}
    offset = None

    while True:
        batch, offset = client.scroll(
            collection_name=COLLECTION_NAME,
            limit=500,
            offset=offset,
            with_payload=True,
            with_vectors=False
        )

        for point in batch:
            points[str(point.id)] = point.payload

        if offset is None:
            break

    client.close()
    return points


def main():
    questions = load_questions()

    with open(QRELS_FILE, encoding="utf-8") as f:
        qrels = json.load(f)

    with open(RESULTS_FILE, encoding="utf-8") as f:
        evaluation = json.load(f)

    failed_ids = {
        row["query_id"]
        for row in evaluation["details"]
        if row["strategy"] == "dense"
        and row["top_k"] == 5
        and row["recall"] == 0
    }

    print(f"Questions en échec Dense @5 : {len(failed_ids)}")
    print("IDs :", sorted(failed_ids))

    points = load_qdrant_points()

    engine = HybridSearchEngine(
        candidate_k=30,
        use_reranker=False
    )

    for query_id in sorted(failed_ids):
        question = questions[query_id]
        expected_ids = qrels.get(query_id, [])

        print("\n" + "=" * 100)
        print(f"{query_id} | Langue : {question.get('language')}")
        print("QUESTION :", question["question"])
        print("SOURCE ATTENDUE :", question.get("source"))
        print("ARTICLE ATTENDU :", question.get("article_number"))

        print("\n--- CHUNKS ATTENDUS ---")
        for point_id in expected_ids:
            payload = points.get(str(point_id), {})
            metadata = payload.get("metadata", {})

            print(
                f"Point={point_id} | "
                f"Chunk={payload.get('chunk_id')} | "
                f"Document={payload.get('document_id')} | "
                f"Article={metadata.get('article_number')} | "
                f"Langue={metadata.get('language')}"
            )

        print("\n--- TOP 10 DENSE ---")
        results = engine.dense_engine.search(
            question["question"],
            top_k=10
        )

        for rank, result in enumerate(results, start=1):
            metadata = result.get("metadata", {})

            print(
                f"\n#{rank} | "
                f"Score={result.get('score')} | "
                f"Chunk={result.get('chunk_id')} | "
                f"Document={result.get('document_id')} | "
                f"Langue={metadata.get('language')} | "
                f"Article={metadata.get('article_number')} | "
                f"Type={metadata.get('content_type')}"
            )

            print("Texte :", result.get("text", "")[:350].replace("\n", " "))

    engine.dense_engine.close()


if __name__ == "__main__":
    main()
