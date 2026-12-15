import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
import csv
import json
import re
from pathlib import Path

from qdrant_client import QdrantClient

from src.retrieval.hybrid_search import HybridSearchEngine


# ============================================================
# CONFIGURATION
# ============================================================



QUESTIONS_FILE = PROJECT_ROOT / "data" / "benchmark" / "questions_fr_en.jsonl"

QRELS_FILE = PROJECT_ROOT / "data" / "benchmark" / "qrels_expanded_fr_en.json"

OUTPUT_JSON = PROJECT_ROOT / "data" / "benchmark" / "retrieval_results_fr_en.json"
OUTPUT_CSV = PROJECT_ROOT / "data" / "benchmark" / "retrieval_results_fr_en.csv"
QDRANT_URL = "http://localhost:6333"
COLLECTION_NAME = "compliance_legal_chunks"

CANDIDATE_K = 30
TOP_K_VALUES = [5, 10]
RRF_K = 60


# ============================================================
# CHARGEMENT DES DONNEES
# ============================================================

def load_questions():
    questions = []

    with open(QUESTIONS_FILE, encoding="utf-8") as file:
        for line in file:
            if line.strip():
                questions.append(json.loads(line))

    return questions


def load_qrels():
    with open(QRELS_FILE, encoding="utf-8") as file:
        return json.load(file)


def load_point_mapping():
    """Convertit les IDs numériques Qdrant en chunk_id."""
    client = QdrantClient(url=QDRANT_URL)
    mapping = {}
    offset = None

    while True:
        points, next_offset = client.scroll(
            collection_name=COLLECTION_NAME,
            limit=256,
            offset=offset,
            with_payload=["chunk_id"],
            with_vectors=False
        )

        for point in points:
            payload = point.payload or {}
            chunk_id = payload.get("chunk_id")

            if chunk_id:
                mapping[str(point.id)] = chunk_id

        if next_offset is None:
            break

        offset = next_offset

    client.close()
    return mapping


def convert_qrels(qrels, point_mapping):
    """Convertit chaque qrel en chunk_id."""
    converted = {}
    missing_ids = []

    for query_id, point_ids in qrels.items():
        converted[query_id] = set()

        for point_id in point_ids:
            chunk_id = point_mapping.get(str(point_id))

            if chunk_id:
                converted[query_id].add(chunk_id)
            else:
                missing_ids.append((query_id, str(point_id)))

    if missing_ids:
        raise ValueError(
            f"{len(missing_ids)} IDs qrels introuvables dans Qdrant. "
            f"Exemples : {missing_ids[:5]}"
        )

    return converted


# ============================================================
# FUSION RRF
# ============================================================

def fuse_results(dense_results, bm25_results):
    fused = {}

    for rank, result in enumerate(dense_results, start=1):
        chunk_id = result["chunk_id"]

        if chunk_id not in fused:
            fused[chunk_id] = {
                **result,
                "rrf_score": 0.0,
                "dense_rank": None,
                "bm25_rank": None
            }

        fused[chunk_id]["rrf_score"] += 1 / (RRF_K + rank)
        fused[chunk_id]["dense_rank"] = rank

    for rank, result in enumerate(bm25_results, start=1):
        chunk_id = result["chunk_id"]

        if chunk_id not in fused:
            fused[chunk_id] = {
                **result,
                "rrf_score": 0.0,
                "dense_rank": None,
                "bm25_rank": None
            }

        fused[chunk_id]["rrf_score"] += 1 / (RRF_K + rank)
        fused[chunk_id]["bm25_rank"] = rank

    return sorted(
        fused.values(),
        key=lambda item: item["rrf_score"],
        reverse=True
    )


# ============================================================
# STRATEGIE ADAPTIVE
# ============================================================

def has_exact_reference(question):
    pattern = r"\b(?:article|art\.?)\s*\d+[a-z]?\b"
    return bool(re.search(pattern, question, re.IGNORECASE))


def select_adaptive_strategy(question, dense_results, bm25_results):
    if has_exact_reference(question):
        return "bm25"

    dense_top = {
        item["chunk_id"] for item in dense_results[:5]
    }

    bm25_top = {
        item["chunk_id"] for item in bm25_results[:5]
    }

    overlap = len(dense_top.intersection(bm25_top))

    if overlap >= 2:
        return "hybrid"

    return "dense"


# ============================================================
# METRIQUES
# ============================================================

def calculate_metrics(results, relevant_chunks, top_k):
    retrieved_ids = [
        item["chunk_id"] for item in results[:top_k]
    ]

    if not relevant_chunks:
        return {
            "recall": 0.0,
            "mrr": 0.0
        }

    relevant_found = sum(
        1 for chunk_id in retrieved_ids
        if chunk_id in relevant_chunks
    )

    recall = relevant_found / len(relevant_chunks)

    reciprocal_rank = 0.0

    for rank, chunk_id in enumerate(retrieved_ids, start=1):
        if chunk_id in relevant_chunks:
            reciprocal_rank = 1.0 / rank
            break

    return {
        "recall": recall,
        "mrr": reciprocal_rank
    }


# ============================================================
# EVALUATION
# ============================================================

def main():
    print("=" * 65)
    print("COMPLIANCE COPILOT - RETRIEVAL BENCHMARK")
    print("=" * 65)

    questions = load_questions()
    qrels = load_qrels()

    print("Questions :", len(questions))

    point_mapping = load_point_mapping()
    print("IDs Qdrant convertis :", len(point_mapping))

    converted_qrels = convert_qrels(qrels, point_mapping)

    engine = HybridSearchEngine(
        candidate_k=CANDIDATE_K,
        rrf_k=RRF_K,
        use_reranker=False
    )

    strategies = ["dense", "bm25", "hybrid", "adaptive"]

    records = []
    strategy_details = {
        name: {k: [] for k in TOP_K_VALUES}
        for name in strategies
    }

    try:
        for index, question_data in enumerate(questions, start=1):
            query_id = question_data["query_id"]
            question = question_data["question"]

            relevant_chunks = converted_qrels.get(query_id, set())

            print(
                f"\n[{index}/{len(questions)}] "
                f"{query_id} ({question_data.get('language')})"
            )

            # Dense retrieval
            dense_results = engine.dense_engine.search(
                question,
                top_k=CANDIDATE_K
            )

            # BM25 retrieval
            bm25_results = engine._bm25_search(question)

            # Hybrid retrieval
            hybrid_results = fuse_results(
                dense_results,
                bm25_results
            )

            # Adaptive retrieval
            selected_strategy = select_adaptive_strategy(
                question,
                dense_results,
                bm25_results
            )

            adaptive_results = {
                "dense": dense_results,
                "bm25": bm25_results,
                "hybrid": hybrid_results
            }[selected_strategy]

            all_results = {
                "dense": dense_results,
                "bm25": bm25_results,
                "hybrid": hybrid_results,
                "adaptive": adaptive_results
            }

            print(
                f"  Stratégie adaptive sélectionnée : "
                f"{selected_strategy}"
            )

            for strategy, results in all_results.items():
                for k in TOP_K_VALUES:
                    metrics = calculate_metrics(
                        results,
                        relevant_chunks,
                        k
                    )

                    strategy_details[strategy][k].append(metrics)

                    records.append({
                        "query_id": query_id,
                        "language": question_data.get("language"),
                        "strategy": strategy,
                        "top_k": k,
                        "recall": metrics["recall"],
                        "mrr": metrics["mrr"],
                        "relevant_chunks": len(relevant_chunks),
                        "retrieved_relevant": sum(
                            1 for item in results[:k]
                            if item["chunk_id"] in relevant_chunks
                        )
                    })

                metrics_5 = calculate_metrics(
                    results, relevant_chunks, 5
                )

                print(
                    f"  {strategy:8s} | "
                    f"Recall@5: {metrics_5['recall']:.3f} | "
                    f"MRR@5: {metrics_5['mrr']:.3f}"
                )

    finally:
        engine.dense_engine.close()

    # ========================================================
    # RESULTATS GLOBAUX
    # ========================================================

    summary = {}

    print("\n" + "=" * 65)
    print("RESULTATS GLOBAUX")
    print("=" * 65)

    for strategy in strategies:
        summary[strategy] = {}

        print(f"\n{strategy.upper()}")

        for k in TOP_K_VALUES:
            values = strategy_details[strategy][k]

            mean_recall = sum(
                item["recall"] for item in values
            ) / len(values)

            mean_mrr = sum(
                item["mrr"] for item in values
            ) / len(values)

            summary[strategy][f"Recall@{k}"] = round(
                mean_recall, 4
            )
            summary[strategy][f"MRR@{k}"] = round(
                mean_mrr, 4
            )

            print(
                f"Recall@{k}: {mean_recall:.4f} | "
                f"MRR@{k}: {mean_mrr:.4f}"
            )

    output = {
        "configuration": {
            "questions": len(questions),
            "qrels_file": QRELS_FILE.name,
            "candidate_k": CANDIDATE_K,
            "rrf_k": RRF_K,
            "reranker": False,
            "top_k_values": TOP_K_VALUES
        },
        "summary": summary,
        "details": records
    }

    with open(OUTPUT_JSON, "w", encoding="utf-8") as file:
        json.dump(output, file, ensure_ascii=False, indent=2)

    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=list(records[0].keys())
        )
        writer.writeheader()
        writer.writerows(records)

    print("\nFichiers générés :")
    print(" -", OUTPUT_JSON.relative_to(PROJECT_ROOT))
    print(" -", OUTPUT_CSV.relative_to(PROJECT_ROOT))

    print("\nBenchmark terminé.")


if __name__ == "__main__":
    main()
