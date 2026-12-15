"""Analyse des questions jamais retrouvées (recall@10 = 0 pour toutes les stratégies).

Pour chaque question : la question, le(s) passage(s) attendu(s) (qrels) et les
5 premiers passages renvoyés par le dense. Permet de décider si l'échec vient
de la question, du qrel ou du retrieval. Aucun appel LLM.

Usage : python -m scripts.benchmark.inspect_failed_questions
        python -m scripts.benchmark.inspect_failed_questions Q002 Q037
Sortie : data/evaluation/failed_questions_report.md
"""

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

QUESTIONS_FILE = PROJECT_ROOT / "data" / "benchmark" / "questions.jsonl"
QRELS_FILE = PROJECT_ROOT / "data" / "benchmark" / "qrels_expanded.json"
OUT_FILE = PROJECT_ROOT / "data" / "evaluation" / "failed_questions_report.md"
COLLECTION = "compliance_legal_chunks"
DEFAULT_IDS = ["Q002", "Q012", "Q037", "Q040", "Q042"]


def describe(payload):
    meta = payload.get("metadata") or {}
    return (f"{payload.get('document_id')} · art. {meta.get('article_number')} · "
            f"{payload.get('chunk_id')}")


def main():
    ids = sys.argv[1:] or DEFAULT_IDS
    from src.retrieval.search_engine import QdrantLegalSearchEngine

    with open(QUESTIONS_FILE, encoding="utf-8") as f:
        questions = {q["query_id"]: q for q in map(json.loads, filter(str.strip, f))}
    with open(QRELS_FILE, encoding="utf-8") as f:
        qrels = json.load(f)

    engine = QdrantLegalSearchEngine()
    lines = ["# Questions jamais retrouvées : analyse\n"]
    try:
        for qid in ids:
            q = questions[qid]
            lines.append(f"## {qid} ({q['language']}, source attendue : {q.get('source')})\n")
            lines.append(f"**Question :** {q['question']}\n")
            lines.append(f"**Réponse de référence :** {q.get('answer')}\n")
            expected = engine.client.retrieve(COLLECTION, ids=[int(i) for i in qrels.get(qid, [])],
                                              with_payload=True)
            lines.append("**Passage(s) attendu(s) (qrels) :**\n")
            for p in expected:
                lines.append(f"- {describe(p.payload)}\n\n  > {p.payload.get('text', '')[:400]}\n")
            lines.append("**Top 5 dense :**\n")
            for rank, r in enumerate(engine.search(q["question"], top_k=5), 1):
                meta = r.get("metadata") or {}
                lines.append(f"{rank}. {r['document_id']} · art. {meta.get('article_number')} · "
                             f"score {r['score']:.3f}\n")
            lines.append("**Diagnostic (à compléter) :** question ambiguë / qrel incorrect / "
                         "échec du retrieval\n\n---\n")
    finally:
        engine.close()

    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print("Rapport écrit dans", OUT_FILE)


if __name__ == "__main__":
    main()
