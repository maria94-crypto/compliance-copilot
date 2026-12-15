import json
import re
import unicodedata
from pathlib import Path
from collections import Counter
from qdrant_client import QdrantClient


# ============================================================
# CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

QUESTIONS_FILE = PROJECT_ROOT / "data" / "benchmark" / "questions.jsonl"
OUTPUT_DIR = PROJECT_ROOT / "data" / "benchmark"

COLLECTION_NAME = "compliance_legal_chunks"
QDRANT_URL = "http://localhost:6333"

NGRAM_SIZE = 5


# ============================================================
# NORMALISATION
# ============================================================

def normalize_text(text):
    """Normalise le texte sans supprimer les caractères arabes."""
    text = unicodedata.normalize("NFKC", str(text)).lower()
    tokens = re.findall(r"[^\W_]+", text, flags=re.UNICODE)
    return tokens


def normalize_article_number(number):
    """Normalise les numéros d'articles pour comparer les formats."""
    value = unicodedata.normalize("NFKC", str(number)).lower().strip()

    if value in {"premier", "première", "1er", "1ère"}:
        return "1"

    # 4_bis, 4 bis et 4-bis deviennent 4bis
    return re.sub(r"[^a-z0-9]", "", value)


def get_ngrams(text, n=NGRAM_SIZE):
    tokens = normalize_text(text)

    if len(tokens) < n:
        return set()

    return {
        tuple(tokens[i:i + n])
        for i in range(len(tokens) - n + 1)
    }


# ============================================================
# CHARGEMENT DES QUESTIONS
# ============================================================

def load_questions():
    questions = []

    with open(QUESTIONS_FILE, "r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                questions.append(json.loads(line))

    return questions


# ============================================================
# CHARGEMENT DE TOUS LES CHUNKS QDRANT
# ============================================================

def load_qdrant_chunks():
    client = QdrantClient(url=QDRANT_URL)

    chunks = []
    offset = None

    print("Connexion à Qdrant...")
    print(f"Collection : {COLLECTION_NAME}")

    while True:
        points, next_offset = client.scroll(
            collection_name=COLLECTION_NAME,
            limit=256,
            offset=offset,
            with_payload=True,
            with_vectors=False
        )

        for point in points:
            payload = point.payload or {}
            metadata = payload.get("metadata") or {}

            chunks.append({
                "point_id": str(point.id),
                "document_id": payload.get("document_id"),
                "article_number": metadata.get("article_number"),
                "content_type": metadata.get("content_type"),
                "text": payload.get("text", "")
            })

        if next_offset is None:
            break

        offset = next_offset

    print(f"Chunks récupérés : {len(chunks)}")
    return chunks


# ============================================================
# CONSTRUCTION DES QRELS
# ============================================================

def build_qrels(questions, chunks):
    qrels = {}
    qrels_trec = {}
    unmatched = []

    for question in questions:
        query_id = question["query_id"]
        source = question["source"]
        article_number = normalize_article_number(
            question["article_number"]
        )

        passage = question.get("passage", "")
        passage_ngrams = get_ngrams(passage)

        # Retrouver les chunks du document et de l'article concernés
        article_chunks = [
            chunk for chunk in chunks
            if chunk["document_id"] == source
            and chunk["content_type"] == "article"
            and normalize_article_number(chunk["article_number"])
                == article_number
        ]

        # Appliquer la méthode des 5-grammes
        relevant_ids = []

        if passage_ngrams:
            for chunk in article_chunks:
                chunk_ngrams = get_ngrams(chunk["text"])

                if passage_ngrams.intersection(chunk_ngrams):
                    relevant_ids.append(chunk["point_id"])

        qrels[query_id] = sorted(set(relevant_ids))

        # Format standard : query_id -> document_id -> relevance
        qrels_trec[query_id] = {
            point_id: 1 for point_id in qrels[query_id]
        }

        if not article_chunks:
            reason = "article_not_found_in_qdrant"
        elif not passage_ngrams:
            reason = "passage_has_less_than_5_tokens"
        elif not relevant_ids:
            reason = "no_5gram_overlap"
        else:
            reason = None

        if reason:
            unmatched.append({
                "query_id": query_id,
                "source": source,
                "article_number": question["article_number"],
                "language": question.get("language"),
                "reason": reason,
                "article_chunks_found": len(article_chunks)
            })

    return qrels, qrels_trec, unmatched


# ============================================================
# SAUVEGARDE ET RAPPORT
# ============================================================

def save_json(data, path):
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def main():
    print("=" * 60)
    print("COMPLIANCE COPILOT - QRELS GENERATION")
    print("=" * 60)

    questions = load_questions()
    print(f"Questions chargées : {len(questions)}")

    chunks = load_qdrant_chunks()

    qrels, qrels_trec, unmatched = build_qrels(
        questions,
        chunks
    )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    save_json(qrels, OUTPUT_DIR / "qrels.json")
    save_json(qrels_trec, OUTPUT_DIR / "qrels_trec.json")
    save_json(unmatched, OUTPUT_DIR / "qrels_unmatched.json")

    relevant_queries = sum(
        1 for ids in qrels.values() if ids
    )

    total_relevant_chunks = sum(
        len(ids) for ids in qrels.values()
    )

    print("\n" + "=" * 60)
    print("RÉSULTATS")
    print("=" * 60)

    print(f"Total questions       : {len(questions)}")
    print(f"Questions avec qrels  : {relevant_queries}")
    print(f"Questions sans qrels  : {len(unmatched)}")
    print(f"Chunks pertinents     : {total_relevant_chunks}")

    print("\nRépartition des questions sans correspondance :")
    reasons = Counter(item["reason"] for item in unmatched)

    for reason, count in reasons.items():
        print(f"  {reason}: {count}")

    print("\nFichiers générés :")
    print("  - data/benchmark/qrels.json")
    print("  - data/benchmark/qrels_trec.json")
    print("  - data/benchmark/qrels_unmatched.json")

    print("\nExemples de qrels :")
    for query_id in list(qrels.keys())[:5]:
        print(f"  {query_id}: {qrels[query_id]}")

    print("\nTerminé.")


if __name__ == "__main__":
    main()
