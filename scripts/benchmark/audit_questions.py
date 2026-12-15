
import sys
import json
import re
import csv
import unicodedata
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from qdrant_client import QdrantClient

# ============================================================
# CONFIGURATION
# ============================================================

COLLECTION = "compliance_legal_chunks"
QUESTIONS_FILE = PROJECT_ROOT / "data/benchmark/questions.jsonl"
QRELS_FILE = PROJECT_ROOT / "data/benchmark/qrels.json"
OUTPUT_DIR = PROJECT_ROOT / "data/benchmark/audit"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ============================================================
# NORMALISATION
# ============================================================

def normalize_article(value):
    if value is None:
        return None

    value = str(value).strip().lower()

    if value in {"premier", "première", "1er", "1ère", "1"}:
        return "1"

    return re.sub(r"[^a-z0-9]", "", value)


def tokenize(text):
    text = unicodedata.normalize("NFKC", str(text)).casefold()
    return re.findall(r"\w+", text, flags=re.UNICODE)


def get_5grams(text):
    tokens = tokenize(text)
    return {
        tuple(tokens[i:i + 5])
        for i in range(len(tokens) - 4)
    }


# ============================================================
# DETECTION LINGUISTIQUE SIMPLE
# ============================================================

FRENCH_WORDS = {
    "le", "la", "les", "des", "une", "un", "est",
    "sont", "dans", "pour", "que", "qui", "du",
    "de", "et", "ou", "avec", "sur", "par",
    "lorsque", "conformément", "données"
}

ENGLISH_WORDS = {
    "the", "a", "an", "is", "are", "of", "to",
    "in", "for", "that", "which", "with", "by",
    "when", "this", "these", "under", "shall",
    "must", "data", "processing"
}


def detect_language(text):
    if not text or not text.strip():
        return "empty"

    arabic_chars = sum(
        "\u0600" <= char <= "\u06FF"
        for char in text
    )

    latin_chars = sum(
        ("a" <= char.lower() <= "z")
        for char in text
    )

    if arabic_chars > latin_chars:
        return "ar"

    words = set(tokenize(text))

    fr_score = len(words & FRENCH_WORDS)
    en_score = len(words & ENGLISH_WORDS)

    if fr_score >= 2 and fr_score > en_score:
        return "fr"

    if en_score >= 2 and en_score > fr_score:
        return "en"

    return "unknown"


# ============================================================
# CHARGEMENT DES QUESTIONS ET QRELS
# ============================================================

questions = []

with open(QUESTIONS_FILE, encoding="utf-8") as file:
    for line in file:
        if line.strip():
            questions.append(json.loads(line))

with open(QRELS_FILE, encoding="utf-8") as file:
    qrels = json.load(file)

print("Questions chargées :", len(questions))
print("Qrels chargés :", len(qrels))


# ============================================================
# CHARGEMENT DES CHUNKS QDRANT
# ============================================================

client = QdrantClient(url="http://localhost:6333")

point_mapping = {}

offset = None

while True:
    points, offset = client.scroll(
        collection_name=COLLECTION,
        limit=500,
        offset=offset,
        with_payload=True,
        with_vectors=False
    )

    for point in points:
        point_mapping[str(point.id)] = point.payload

    if offset is None:
        break

client.close()

print("Chunks Qdrant chargés :", len(point_mapping))


# ============================================================
# AUDIT
# ============================================================

report = []

for question in questions:

    qid = question.get("query_id")
    source = question.get("source")
    article = normalize_article(question.get("article_number"))
    language = question.get("language")

    text_question = question.get("question", "")
    answer = question.get("answer", "")
    passage = question.get("passage", "")

    issues = []

    # 1. Vérifier la présence des qrels
    relevant_ids = qrels.get(qid, [])

    if not relevant_ids:
        issues.append("MISSING_QRELS")

    # 2. Vérifier les chunks de référence
    matching_source = []
    matching_article = []
    matching_passage = []

    for pid in relevant_ids:

        payload = point_mapping.get(str(pid))

        if not payload:
            issues.append(f"QREL_POINT_NOT_FOUND:{pid}")
            continue

        metadata = payload.get("metadata", {})

        if payload.get("document_id") == source:
            matching_source.append(pid)

            chunk_article = normalize_article(
                metadata.get("article_number")
            )

            if chunk_article == article:
                matching_article.append(pid)

                chunk_text = payload.get("text", "")

                passage_grams = get_5grams(passage)
                chunk_grams = get_5grams(chunk_text)

                if passage_grams & chunk_grams:
                    matching_passage.append(pid)

    if relevant_ids and not matching_source:
        issues.append("SOURCE_MISMATCH")

    if matching_source and not matching_article:
        issues.append("ARTICLE_MISMATCH")

    if matching_article and not matching_passage:
        issues.append("PASSAGE_NOT_MATCHED")

    # 3. Vérifier les langues
    detected_question_language = detect_language(text_question)
    detected_answer_language = detect_language(answer)

    if (
        detected_question_language != "unknown"
        and detected_question_language != "empty"
        and detected_question_language != language
    ):
        issues.append("QUESTION_LANGUAGE_MISMATCH")

    if (
        detected_answer_language != "unknown"
        and detected_answer_language != "empty"
        and detected_answer_language != language
    ):
        issues.append("ANSWER_LANGUAGE_MISMATCH")

    # 4. Vérifier les champs vides
    if not text_question.strip():
        issues.append("EMPTY_QUESTION")

    if not answer.strip():
        issues.append("EMPTY_ANSWER")

    if not passage.strip():
        issues.append("EMPTY_PASSAGE")

    report.append({
        "query_id": qid,
        "source": source,
        "article_number": question.get("article_number"),
        "language": language,
        "detected_question_language": detected_question_language,
        "detected_answer_language": detected_answer_language,
        "qrels_count": len(relevant_ids),
        "source_match": bool(matching_source),
        "article_match": bool(matching_article),
        "passage_match": bool(matching_passage),
        "issues": issues,
        "question": text_question,
        "answer": answer
    })


# ============================================================
# EXPORT JSON + CSV
# ============================================================

json_path = OUTPUT_DIR / "audit_report.json"
csv_path = OUTPUT_DIR / "audit_report.csv"

with open(json_path, "w", encoding="utf-8") as file:
    json.dump(report, file, ensure_ascii=False, indent=2)

with open(csv_path, "w", encoding="utf-8-sig", newline="") as file:

    fieldnames = [
        "query_id",
        "source",
        "article_number",
        "language",
        "detected_question_language",
        "detected_answer_language",
        "qrels_count",
        "source_match",
        "article_match",
        "passage_match",
        "issues",
        "question",
        "answer"
    ]

    writer = csv.DictWriter(file, fieldnames=fieldnames)
    writer.writeheader()

    for row in report:
        csv_row = row.copy()
    csv_row["issues"] = " | ".join(row["issues"])
    writer.writerow(csv_row)

# ============================================================
# SUMMARY
# ============================================================

valid = sum(1 for row in report if not row["issues"])

print("\n" + "=" * 65)
print("COMPLIANCE COPILOT - QUESTION AUDIT")
print("=" * 65)

print("Total questions :", len(report))
print("Sans anomalie automatique :", valid)
print("Avec anomalies :", len(report) - valid)

print("\nDétail des anomalies :")

issue_counts = {}

for row in report:
    for issue in row["issues"]:
        issue_type = issue.split(":")[0]
        issue_counts[issue_type] = issue_counts.get(issue_type, 0) + 1

for issue, count in sorted(issue_counts.items()):
    print(f"  {issue}: {count}")

print("\nQuestions à examiner :")

for row in report:
    if row["issues"]:
        print(
            f"\n{row['query_id']} | {row['source']} "
            f"| Article {row['article_number']}"
        )
        print("Anomalies :", ", ".join(row["issues"]))
        print("Question :", row["question"])

print("\nRapports enregistrés :")
print(json_path)
print(csv_path)
