
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BENCHMARK_DIR = PROJECT_ROOT / "data" / "benchmark"

# Fichiers sources
QUESTIONS_FILE = BENCHMARK_DIR / "questions.jsonl"
QRELS_FILE = BENCHMARK_DIR / "qrels.json"
EXPANDED_QRELS_FILE = BENCHMARK_DIR / "qrels_expanded.json"
EXPANDED_TREC_FILE = BENCHMARK_DIR / "qrels_expanded_trec.json"

# Fichiers filtrés
OUTPUT_QUESTIONS = BENCHMARK_DIR / "questions_fr_en.jsonl"
OUTPUT_QRELS = BENCHMARK_DIR / "qrels_fr_en.json"
OUTPUT_EXPANDED = BENCHMARK_DIR / "qrels_expanded_fr_en.json"
OUTPUT_TREC = BENCHMARK_DIR / "qrels_expanded_fr_en_trec.json"


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# 1. Filtrer les questions
questions = []

with open(QUESTIONS_FILE, encoding="utf-8") as f:
    for line in f:
        if line.strip():
            question = json.loads(line)

            if question.get("language") in ["fr", "en"]:
                questions.append(question)

kept_ids = {q["query_id"] for q in questions}

# 2. Enregistrer les questions filtrées
with open(OUTPUT_QUESTIONS, "w", encoding="utf-8") as f:
    for question in questions:
        f.write(json.dumps(question, ensure_ascii=False) + "\n")


# 3. Filtrer les qrels stricts
qrels = load_json(QRELS_FILE)
qrels_filtered = {
    qid: chunks
    for qid, chunks in qrels.items()
    if qid in kept_ids
}

with open(OUTPUT_QRELS, "w", encoding="utf-8") as f:
    json.dump(qrels_filtered, f, ensure_ascii=False, indent=2)


# 4. Filtrer les qrels enrichis
expanded = load_json(EXPANDED_QRELS_FILE)
expanded_filtered = {
    qid: chunks
    for qid, chunks in expanded.items()
    if qid in kept_ids
}

with open(OUTPUT_EXPANDED, "w", encoding="utf-8") as f:
    json.dump(expanded_filtered, f, ensure_ascii=False, indent=2)


# 5. Filtrer les qrels enrichis au format TREC
trec = load_json(EXPANDED_TREC_FILE)
trec_filtered = {
    qid: chunks
    for qid, chunks in trec.items()
    if qid in kept_ids
}

with open(OUTPUT_TREC, "w", encoding="utf-8") as f:
    json.dump(trec_filtered, f, ensure_ascii=False, indent=2)


# 6. Vérifications
from collections import Counter

distribution = Counter(q["language"] for q in questions)

print("=" * 55)
print("BENCHMARK FRANÇAIS / ANGLAIS")
print("=" * 55)

print("Questions conservées :", len(questions))
print("Répartition :", dict(distribution))
print("Qrels stricts :", len(qrels_filtered))
print("Qrels enrichis :", len(expanded_filtered))
print("Qrels TREC :", len(trec_filtered))

print("\nFichiers créés :")
for path in [
    OUTPUT_QUESTIONS,
    OUTPUT_QRELS,
    OUTPUT_EXPANDED,
    OUTPUT_TREC
]:
    print("-", path.relative_to(PROJECT_ROOT))

assert len(questions) == 26
assert set(distribution) == {"fr", "en"}
assert set(expanded_filtered) == kept_ids

print("\nVérification réussie.")
