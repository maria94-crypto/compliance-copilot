# =====================================================================
# Cellules à coller dans notebooks/04_generation_ragas_evaluation.ipynb
# (à la suite des cellules existantes ; chaque bloc "# %%" = 1 cellule)
#
# Pré-requis déjà définis dans le notebook : PROJECT_ROOT, results,
# metrics, bge_adapter, judge_llm_fixed / ragas_judge.
# =====================================================================

# %% [CELLULE A] Juge moins coûteux en tokens
# gpt-oss-120b est un modèle de raisonnement : ses tokens de réflexion
# comptent dans le quota TPD. reasoning_effort="low" les réduit fortement.
# answer_relevancy génère `strictness` questions (3 par défaut) : 1 suffit ici.
import os
from langchain_groq import ChatGroq
from ragas.llms.base import LangchainLLMWrapper

JUDGE_MODEL = "openai/gpt-oss-120b"   # garder le même juge pour les 56 questions

judge_llm_fixed = ChatGroq(
    model=JUDGE_MODEL,
    api_key=os.getenv("GROQ_API_KEY_1"),
    temperature=0,
    max_tokens=2048,
    timeout=180,
    n=1,
    reasoning_effort="low",
)
ragas_judge = LangchainLLMWrapper(langchain_llm=judge_llm_fixed, bypass_n=True)

for m in metrics:
    if m.name == "answer_relevancy":
        m.strictness = 1
print("Juge :", JUDGE_MODEL, "| metrics :", [m.name for m in metrics])


# %% [CELLULE B] Évaluation incrémentale PAR MÉTRIQUE (checkpoint au niveau question×métrique)
# Correction d'un bug de l'ancienne fonction : la colonne RAGAS s'appelle
# "factual_correctness(mode=f1)", elle était donc ignorée par le filtre
# `key in [... "factual_correctness"]`.
#
# Ordre : faithfulness pour les 56 questions d'abord, puis answer_relevancy,
# context_recall, context_precision, factual_correctness. Si le quota s'épuise,
# on a au moins les métriques prioritaires sur tout le benchmark.
import json
import math
from ragas import EvaluationDataset, evaluate
from ragas.dataset_schema import SingleTurnSample

SCORES_FILE = PROJECT_ROOT / "data" / "benchmark" / "ragas_metric_scores.jsonl"
METRIC_ORDER = ["faithfulness", "answer_relevancy", "context_recall",
                "context_precision", "factual_correctness"]
metric_by_name = {m.name: m for m in metrics}
QUOTA_MARKERS = ("rate_limit", "429", "tokens per day", "TPD")


def load_scores():
    done = {}
    if SCORES_FILE.exists():
        with SCORES_FILE.open(encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    item = json.loads(line)
                    done[(item["query_id"], item["metric"])] = item
    return done


def score_one(record, metric):
    sample = SingleTurnSample(user_input=record["question"], response=record["answer"],
                              retrieved_contexts=record["contexts"], reference=record["ground_truth"])
    ev = evaluate(dataset=EvaluationDataset(samples=[sample]), metrics=[metric],
                  llm=ragas_judge, embeddings=bge_adapter,
                  raise_exceptions=True, batch_size=1, show_progress=False)
    row = ev.to_pandas().iloc[0]
    col = next(c for c in row.index if c.startswith(metric.name))
    value = row[col]
    return None if value is None or (isinstance(value, float) and math.isnan(value)) else float(value)


def run_ragas_by_metric(only_metrics=None, retry_errors=False):
    done = load_scores()
    todo = [(m, r) for m in (only_metrics or METRIC_ORDER) for r in results
            if (r["query_id"], m) not in done
            or (retry_errors and done[(r["query_id"], m)].get("error"))]
    print(f"Déjà faits : {len(done)} | à faire : {len(todo)}")

    for i, (mname, record) in enumerate(todo, 1):
        qid = record["query_id"]
        item = {"query_id": qid, "language": record["language"], "source": record["source"],
                "metric": mname, "judge": JUDGE_MODEL}
        try:
            item["score"] = score_one(record, metric_by_name[mname])
        except Exception as e:  # noqa: BLE001
            msg = str(e)
            if any(k.lower() in msg.lower() for k in QUOTA_MARKERS):
                print(f"\n⛔ Quota Groq atteint sur {qid}/{mname}. Rien n'est perdu : relance plus tard.")
                print(msg[:300])
                return
            item["score"], item["error"] = None, msg[:300]   # erreur de parsing, etc. : on avance
        with SCORES_FILE.open("a", encoding="utf-8") as f:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
        print(f"[{i}/{len(todo)}] {qid} {mname} = {item['score']}"
              + (f"  (erreur : {item['error'][:80]})" if item.get("error") else ""))
    print("✅ Terminé.")


run_ragas_by_metric()
# Conseil : après ~5 questions, regarde la conso sur console.groq.com (Usage)
# pour estimer combien de jours il faut pour finir.


# %% [CELLULE C] État d'avancement + agrégation (aucun appel LLM)
import pandas as pd

df = pd.DataFrame(load_scores().values())
if df.empty:
    print("Aucun score enregistré.")
else:
    dup = df.duplicated(["query_id", "metric"]).sum()
    print("Doublons question×métrique :", dup)
    print("\nAvancement par métrique (scores valides / erreurs) :")
    print(df.groupby("metric").agg(valides=("score", "count"),
                                   erreurs=("error", lambda s: s.notna().sum()) if "error" in df else ("score", "size"))
            .reindex(METRIC_ORDER))

    wide = df.pivot_table(index=["query_id", "language"], columns="metric",
                          values="score", aggfunc="first").reset_index()
    cols = [m for m in METRIC_ORDER if m in wide.columns]
    summary = pd.concat(
        [wide[cols].mean().rename("global"),
         wide.groupby("language")[cols].mean().T,
         wide[cols].count().rename("n")], axis=1).round(3)
    display(summary)

    out_dir = PROJECT_ROOT / "data" / "evaluation"
    out_dir.mkdir(parents=True, exist_ok=True)
    wide.to_csv(out_dir / "ragas_per_question.csv", index=False, encoding="utf-8")
    summary.to_csv(out_dir / "ragas_summary.csv", encoding="utf-8")
    print("Sauvegardé dans", out_dir)


# %% [CELLULE D] Exactitude des citations sur les 56 réponses (aucun appel LLM)
# Le cahier des charges demande « fidélité » ET « exactitude des citations ».
import re
import pandas as pd

CIT = re.compile(r"\[S(\d+)\]", re.I)
SENT = re.compile(r"[^.!?؟\n]+[.!?؟]?")
rows = []
for r in results:
    ans = r["answer"] or ""
    cited = {int(x) for x in CIT.findall(ans)}
    n_ctx = len(r["contexts"])
    valid = {c for c in cited if 1 <= c <= n_ctx}
    sentences = [s.strip() for s in SENT.findall(ans) if len(s.strip()) > 20]
    cv = r.get("citation_validation") or {}
    rows.append({
        "query_id": r["query_id"], "language": r["language"],
        "status_completed": r["status"] == "completed",
        "validator_is_valid": bool(cv.get("is_valid")) if cv else None,
        "has_citation": bool(cited),
        "citation_precision": len(valid) / len(cited) if cited else 0.0,
        "sentence_citation_rate": (sum(bool(CIT.search(s)) for s in sentences) / len(sentences)) if sentences else 0.0,
        "unsupported_claims": len(cv.get("unsupported_claims", []) or []),
        "article_mismatches": len(cv.get("article_mismatches", []) or []),
    })
cit = pd.DataFrame(rows)
metrics_cols = ["status_completed", "has_citation", "citation_precision",
                "sentence_citation_rate", "unsupported_claims", "article_mismatches"]
cit_summary = pd.concat([cit[metrics_cols].mean().rename("global"),
                         cit.groupby("language")[metrics_cols].mean().T], axis=1).round(3)
display(cit_summary)
cit_summary.to_csv(PROJECT_ROOT / "data" / "evaluation" / "citation_summary.csv", encoding="utf-8")
