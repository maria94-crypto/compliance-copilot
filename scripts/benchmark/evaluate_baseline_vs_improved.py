"""Benchmark final du retrieval : baseline vs versions améliorées (56 questions).

Stratégies comparées (recherche globale, sans filtre de document) :
  dense               baseline : BGE-M3 seul
  bm25                lexical seul
  hybrid              RRF(dense, BM25)
  adaptive_v1         règle d'origine (référence d'article -> BM25)
  adaptive_v2         référence d'article -> dense (BM25 ambigu : « article 2 »
                      existe dans les 7 documents)
  dense+rerank        top-N dense reclassé par bge-reranker-v2-m3
  hybrid+rerank       top-N hybride reclassé par bge-reranker-v2-m3

Usage (Qdrant démarré, depuis la racine du projet) :
    python -m scripts.benchmark.evaluate_baseline_vs_improved
    python -m scripts.benchmark.evaluate_baseline_vs_improved --no-rerank   # rapide

Sorties : data/evaluation/retrieval_final_summary.csv (global + par langue)
          data/evaluation/retrieval_final_per_question.csv
"""

import argparse
import json
import re
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd  # noqa: E402

QUESTIONS_FILE = PROJECT_ROOT / "data" / "benchmark" / "questions.jsonl"
QRELS_FILE = PROJECT_ROOT / "data" / "benchmark" / "qrels_expanded.json"
OUT_DIR = PROJECT_ROOT / "data" / "evaluation"

CANDIDATE_K = 30          # candidats dense / BM25 (comme evaluate_retrieval.py)
RERANK_POOL = 20          # nombre de candidats reclassés par le reranker
RRF_K = 60
TOP_K_VALUES = [5, 10]
RERANKER_MODEL = "BAAI/bge-reranker-v2-m3"

ARTICLE_REF = re.compile(r"\b(?:article|art\.?)\s*\d+[a-z]?\b", re.IGNORECASE)


# ----------------------------------------------------------------------------
# Données
# ----------------------------------------------------------------------------
def load_questions():
    with open(QUESTIONS_FILE, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_qrels_as_chunk_ids(client, collection):
    """Les qrels contiennent des IDs de points Qdrant : on les convertit en chunk_id."""
    with open(QRELS_FILE, encoding="utf-8") as f:
        qrels = json.load(f)
    mapping, offset = {}, None
    while True:
        points, offset = client.scroll(collection_name=collection, limit=256, offset=offset,
                                       with_payload=["chunk_id"], with_vectors=False)
        for p in points:
            if (p.payload or {}).get("chunk_id"):
                mapping[str(p.id)] = p.payload["chunk_id"]
        if offset is None:
            break
    converted = {}
    for qid, ids in qrels.items():
        missing = [i for i in ids if str(i) not in mapping]
        if missing:
            raise ValueError(f"{qid} : IDs qrels introuvables dans Qdrant : {missing}")
        converted[qid] = {mapping[str(i)] for i in ids}
    return converted


# ----------------------------------------------------------------------------
# Stratégies
# ----------------------------------------------------------------------------
def rrf(dense, bm25):
    fused = {}
    for results in (dense, bm25):
        for rank, r in enumerate(results, start=1):
            item = fused.setdefault(r["chunk_id"], {**r, "rrf_score": 0.0})
            item["rrf_score"] += 1 / (RRF_K + rank)
    return sorted(fused.values(), key=lambda x: x["rrf_score"], reverse=True)


def overlap_top5(dense, bm25):
    return len({r["chunk_id"] for r in dense[:5]} & {r["chunk_id"] for r in bm25[:5]})


def adaptive(question, dense, bm25, hybrid, exact_ref_strategy):
    if ARTICLE_REF.search(question):
        return {"bm25": bm25, "dense": dense}[exact_ref_strategy]
    return hybrid if overlap_top5(dense, bm25) >= 2 else dense


def rerank(reranker, question, candidates):
    pool = candidates[:RERANK_POOL]
    if not pool:
        return []
    scores = reranker.compute_score([[question, c["text"]] for c in pool],
                                    normalize=True, max_length=512, batch_size=8)
    if not isinstance(scores, list):
        scores = [scores]
    return [c for _, c in sorted(zip(scores, pool), key=lambda x: x[0], reverse=True)]


# ----------------------------------------------------------------------------
# Métriques (mêmes définitions que evaluate_retrieval.py)
# ----------------------------------------------------------------------------
def metrics(results, relevant, k):
    ids = [r["chunk_id"] for r in results[:k]]
    if not relevant:
        return 0.0, 0.0
    recall = sum(1 for i in ids if i in relevant) / len(relevant)
    mrr = next((1.0 / rank for rank, i in enumerate(ids, 1) if i in relevant), 0.0)
    return recall, mrr


def summarize(df):
    rows = []
    for (strategy, k), g in df.groupby(["strategy", "top_k"]):
        row = {"strategy": strategy, "top_k": k,
               "recall_all": g.recall.mean(), "mrr_all": g.mrr.mean()}
        for lang, gl in g.groupby("language"):
            row[f"recall_{lang}"] = gl.recall.mean()
            row[f"mrr_{lang}"] = gl.mrr.mean()
        rows.append(row)
    return pd.DataFrame(rows).round(4)


# ----------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-rerank", action="store_true", help="ne pas charger le reranker")
    args = parser.parse_args()

    from src.retrieval.hybrid_search import HybridSearchEngine

    questions = load_questions()
    engine = HybridSearchEngine(candidate_k=CANDIDATE_K, rrf_k=RRF_K, use_reranker=False)
    dense_engine = engine.dense_engine
    qrels = load_qrels_as_chunk_ids(dense_engine.client, "compliance_legal_chunks")

    reranker = None
    if not args.no_rerank:
        from FlagEmbedding import FlagReranker
        print(f"Chargement du reranker {RERANKER_MODEL} (CPU)...")
        try:
            reranker = FlagReranker(RERANKER_MODEL, use_fp16=False, devices="cpu")
        except TypeError:  # anciennes versions de FlagEmbedding
            reranker = FlagReranker(RERANKER_MODEL, use_fp16=False)

    records, t0 = [], time.time()
    try:
        for i, q in enumerate(questions, start=1):
            qid, text, lang = q["query_id"], q["question"], q["language"]
            relevant = qrels.get(qid, set())

            dense = dense_engine.search(text, top_k=CANDIDATE_K)
            bm25 = engine._bm25_search(text)
            hybrid = rrf(dense, bm25)
            runs = {
                "dense": dense,
                "bm25": bm25,
                "hybrid": hybrid,
                "adaptive_v1": adaptive(text, dense, bm25, hybrid, "bm25"),
                "adaptive_v2": adaptive(text, dense, bm25, hybrid, "dense"),
            }
            if reranker:
                runs["dense+rerank"] = rerank(reranker, text, dense)
                runs["hybrid+rerank"] = rerank(reranker, text, hybrid)

            for strategy, results in runs.items():
                for k in TOP_K_VALUES:
                    rec, mrr = metrics(results, relevant, k)
                    records.append({"query_id": qid, "language": lang, "strategy": strategy,
                                    "top_k": k, "recall": rec, "mrr": mrr})
            r5 = {s: metrics(r, relevant, 5)[0] for s, r in runs.items()}
            print(f"[{i}/{len(questions)}] {qid} ({lang}) R@5 " +
                  " ".join(f"{s}={v:.2f}" for s, v in r5.items()))
    finally:
        dense_engine.close()

    df = pd.DataFrame(records)
    summary = summarize(df)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_DIR / "retrieval_final_per_question.csv", index=False, encoding="utf-8")
    summary.to_csv(OUT_DIR / "retrieval_final_summary.csv", index=False, encoding="utf-8")

    pd.set_option("display.width", 200)
    for k in TOP_K_VALUES:
        print(f"\n=== Top-{k} (global et par langue) ===")
        print(summary[summary.top_k == k].drop(columns="top_k").set_index("strategy").to_string())
    print(f"\nDurée : {time.time() - t0:.0f}s — résultats dans {OUT_DIR}")


if __name__ == "__main__":
    main()
