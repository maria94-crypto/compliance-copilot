"""Recalcule le statut des 56 réponses sauvegardées avec la règle stricte des citations.

Aucun appel LLM et aucune modification de generation_results.jsonl : le résultat
est écrit dans un fichier séparé (data/evaluation/citation_status_revalidated.csv).

Règle ajoutée : une réponse sans aucune citation [Sx], ou qui cite une source
inexistante, ne peut pas être « completed ».

Usage : python -m scripts.benchmark.recompute_citation_status
"""

import json
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd  # noqa: E402

RESULTS_FILE = PROJECT_ROOT / "data" / "benchmark" / "generation_results.jsonl"
OUT_FILE = PROJECT_ROOT / "data" / "evaluation" / "citation_status_revalidated.csv"
CITATION_RE = re.compile(r"\[S(\d+)\]", re.IGNORECASE)


def main():
    with open(RESULTS_FILE, encoding="utf-8") as f:
        results = [json.loads(line) for line in f if line.strip()]

    rows = []
    for r in results:
        cited = {int(n) for n in CITATION_RE.findall(r.get("answer") or "")}
        n_ctx = len(r.get("contexts") or [])
        unknown = sorted(c for c in cited if not 1 <= c <= n_ctx)
        old = r.get("status")
        strict_ok = bool(cited) and not unknown
        new = old if (old != "completed" or strict_ok) else "citation_warning"
        rows.append({
            "query_id": r["query_id"], "language": r["language"],
            "status_before": old, "status_after": new,
            "citations": len(cited), "unknown_source_ids": ",".join(f"S{u}" for u in unknown),
            "changed": old != new,
        })

    df = pd.DataFrame(rows)
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_FILE, index=False, encoding="utf-8")

    print("=== Statuts avant / après la règle stricte ===")
    summary = df.groupby("language").agg(
        n=("query_id", "count"),
        completed_avant=("status_before", lambda s: (s == "completed").mean()),
        completed_apres=("status_after", lambda s: (s == "completed").mean()),
        sans_citation=("citations", lambda s: (s == 0).sum()),
    )
    total = pd.DataFrame({
        "n": [len(df)],
        "completed_avant": [(df.status_before == "completed").mean()],
        "completed_apres": [(df.status_after == "completed").mean()],
        "sans_citation": [(df.citations == 0).sum()],
    }, index=["global"])
    print(pd.concat([total, summary]).round(3).to_string())
    print("\nRéponses dont le statut change :", ", ".join(df[df.changed].query_id) or "aucune")
    print("Fichier :", OUT_FILE)


if __name__ == "__main__":
    main()
