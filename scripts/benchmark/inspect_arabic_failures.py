
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import json
from qdrant_client import QdrantClient
from src.retrieval.hybrid_search import HybridSearchEngine

FAILED_IDS = [
    "Q002", "Q006", "Q010", "Q012", "Q016",
    "Q020", "Q037", "Q040", "Q054"
]

COLLECTION = "compliance_legal_chunks"

# Charger les questions et les qrels
questions = {}
with open(PROJECT_ROOT / "data/benchmark/questions.jsonl", encoding="utf-8") as f:
    for line in f:
        q = json.loads(line)
        questions[q["query_id"]] = q

with open(PROJECT_ROOT / "data/benchmark/qrels.json", encoding="utf-8") as f:
    qrels = json.load(f)

# Associer les IDs numériques Qdrant aux chunk_id
client = QdrantClient(url="http://localhost:6333")
point_mapping = {}

offset = None
while True:
    points, offset = client.scroll(
        collection_name=COLLECTION,
        limit=500,
        offset=offset,
        with_payload=["chunk_id", "document_id", "metadata"],
        with_vectors=False
    )

    for point in points:
        point_mapping[str(point.id)] = point.payload

    if offset is None:
        break

print("Chunks Qdrant chargés :", len(point_mapping))

# Initialiser le moteur
engine = HybridSearchEngine(
    candidate_k=30,
    use_reranker=False
)

try:
    for qid in FAILED_IDS:
        q = questions[qid]
        relevant_ids = set(str(x) for x in qrels.get(qid, []))

        print("\n" + "=" * 100)
        print(qid, "|", q["source"], "| Article", q["article_number"])
        print("QUESTION :", q["question"])
        print("CHUNKS ATTENDUS :", relevant_ids)

        # Montrer les chunks de référence
        for pid in relevant_ids:
            payload = point_mapping.get(pid)
            if payload:
                metadata = payload.get("metadata", {})
                print("\nREFERENCE :", pid, payload.get("chunk_id"))
                print("Document :", payload.get("document_id"))
                print("Article :", metadata.get("article_number"))
                print("Texte :", payload.get("text", "")[:500])
            else:
                print("\nREFERENCE INTROUVABLE DANS LE MAPPING :", pid)

        # Recherche dense réelle
        results = engine.dense_engine.search(
            q["question"],
            top_k=10
        )

        print("\nTOP 10 DENSE :")

        for rank, result in enumerate(results, start=1):
            chunk_id = result.get("chunk_id")
            metadata = result.get("metadata", {})
            is_relevant = chunk_id in {
                point_mapping.get(pid, {}).get("chunk_id")
                for pid in relevant_ids
            }

            marker = "  <--- RELEVANT" if is_relevant else ""

            print(
                f"\n{rank}. {chunk_id}{marker}\n"
                f"   Document : {result.get('document_id')}\n"
                f"   Article : {metadata.get('article_number')}\n"
                f"   Score : {result.get('score')}\n"
                f"   Texte : {result.get('text', '')[:250]}"
            )

finally:
    engine.dense_engine.close()
    client.close()
