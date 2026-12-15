
import json
import os
import re
import time
from pathlib import Path

from groq import Groq


# ============================================================
# CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ARTICLES_DIR = PROJECT_ROOT / "data" / "processed" / "articles"
OUTPUT_FILE = PROJECT_ROOT / "data" / "benchmark" / "questions_groq.jsonl"

MODEL = "openai/gpt-oss-120b"

MAX_ARTICLES = 30
QUESTIONS_PER_ARTICLE = 2

# Documents disponibles dans notre corpus
DOCUMENTS = {
    "TN_2004_63_FR.json": {
        "document_id": "TN_2004_63_FR",
        "language": "fr",
    },
    "EU_GDPR_FR.json": {
        "document_id": "EU_GDPR_FR",
        "language": "fr",
    },
    "EU_GDPR_EN.json": {
        "document_id": "EU_GDPR_EN",
        "language": "en",
    },
    "EU_AI_ACT_FR_CURRENT.json": {
        "document_id": "EU_AI_ACT_FR_CURRENT",
        "language": "fr",
    },
    "EU_AI_ACT_EN_CURRENT.json": {
        "document_id": "EU_AI_ACT_EN_CURRENT",
        "language": "en",
    },
    "EU_AI_ACT_FR.json": {
        "document_id": "EU_AI_ACT_FR",
        "language": "fr",
    },
    "EU_AI_ACT_EN.json": {
        "document_id": "EU_AI_ACT_EN",
        "language": "en",
    },
}

# Initialisation du client Groq
api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise RuntimeError(
        "GROQ_API_KEY introuvable. Configure la variable "
        "d'environnement avant de lancer le script."
    )

client = Groq(
    api_key=api_key,
    timeout=120.0,
    max_retries=2,
)


# ============================================================
# JSON SCHEMA : SORTIE STRUCTUREE
# ============================================================

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "questions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "language": {
                        "type": "string",
                        "enum": ["fr", "en", "ar"],
                    },
                    "question": {"type": "string"},
                    "answer": {"type": "string"},
                    "passage": {"type": "string"},
                },
                "required": [
                    "language",
                    "question",
                    "answer",
                    "passage",
                ],
                "additionalProperties": False,
            },
        },
    },
    "required": ["questions"],
    "additionalProperties": False,
}


# ============================================================
# UTILITAIRES
# ============================================================

def normalize_text(text):
    """Normalise les espaces pour comparer les passages."""
    text = text.replace("\u00ad", "")
    return re.sub(r"\s+", " ", text).strip()


def find_json(filename):
    """Recherche un JSON dans le dossier des articles."""
    matches = list(ARTICLES_DIR.rglob(filename))

    if not matches:
        raise FileNotFoundError(
            f"Fichier introuvable : {filename}"
        )

    return matches[0]


def load_documents():
    documents = []

    for filename, metadata in DOCUMENTS.items():
        path = find_json(filename)

        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)

        articles = []

        for article in data.get("articles", []):
            text = article.get("text", "").strip()

            if len(text.split()) < 30:
                continue

            article_number = (
                article.get("article_number_normalized")
                or article.get("article_number")
                or article.get("article_id")
                or ""
            )

            articles.append({
                "article_number": str(article_number),
                "article_id": str(article.get("article_id", "")),
                "start_page": article.get("start_page"),
                "end_page": article.get("end_page"),
                "text": text,
            })

        documents.append({
            **metadata,
            "filename": filename,
            "articles": articles,
        })

        print(
            f"  {metadata['document_id']} : "
            f"{len(articles)} articles"
        )

    return documents


def select_articles(documents, limit):
    """Sélectionne les articles en alternant les documents."""
    selected = []
    index = 0

    while len(selected) < limit:
        added = False

        for document in documents:
            if index < len(document["articles"]):
                selected.append({
                    "document": document,
                    "article": document["articles"][index],
                })
                added = True

                if len(selected) >= limit:
                    break

        if not added:
            break

        index += 1

    return selected


# ============================================================
# GENERATION AVEC GROQ
# ============================================================

def generate_questions(document, article):
    source_language = document["language"]

    # Limiter le contexte pour éviter les requêtes inutilement longues.
    article_text = article["text"][:8000]

    system_prompt = """
You are an expert legal research assistant creating a benchmark
for a multilingual legal RAG system.

Your task is to create precise, factual questions from legal texts.

Rules:
- Use only the supplied legal article.
- Never invent legal provisions or facts.
- Each answer must be directly supported by its passage.
- Each passage must be copied exactly and continuously
  from the supplied article.
- Do not translate or paraphrase the passage.
- Questions must be clear, specific and useful for evaluating
  legal information retrieval.
- Avoid vague questions.
"""

    user_prompt = f"""
LEGAL DOCUMENT: {document['document_id']}
ARTICLE NUMBER: {article['article_number']}
SOURCE LANGUAGE: {source_language}

Generate exactly TWO questions about this article:

1. One question in {source_language.upper()}.
2. One question in Arabic.

For each question:
- Write a precise question.
- Give a concise factual answer.
- Copy an exact continuous passage from the article.
- The passage must contain at least 8 words.
- Both questions must concern the legal content of this article.

The Arabic question must be answerable using the same legal passage.
Do not translate the passage into Arabic.

ARTICLE TEXT:
{article_text}
"""

    completion = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": "legal_benchmark_questions",
                "strict": True,
                "schema": RESPONSE_SCHEMA,
            },
        },
        reasoning_effort="low",
        max_completion_tokens=1600,
    )

    content = completion.choices[0].message.content

    if not content:
        raise ValueError("Groq a retourné une réponse vide.")

    return json.loads(content)


# ============================================================
# VALIDATION
# ============================================================

def validate_question(question, article, source_language):
    required = [
        "language",
        "question",
        "answer",
        "passage",
    ]

    if not all(key in question for key in required):
        return False

    language = question["language"]

    if language not in (source_language, "ar"):
        return False

    passage = normalize_text(question["passage"])
    article_text = normalize_text(article["text"])

    if len(passage.split()) < 8:
        return False

    if passage not in article_text:
        return False

    if not question["question"].strip():
        return False

    if not question["answer"].strip():
        return False

    return True


# ============================================================
# REPRISE APRES INTERRUPTION
# ============================================================

def load_progress():
    """Charge les langues déjà générées pour chaque article."""
    completed = {}

    if not OUTPUT_FILE.exists():
        return completed

    with OUTPUT_FILE.open("r", encoding="utf-8") as file:
        for line in file:
            try:
                item = json.loads(line)

                key = (
                    item["source"],
                    item["article_number"],
                )

                completed.setdefault(key, set()).add(
                    item["language"]
                )

            except (json.JSONDecodeError, KeyError):
                continue

    return completed


# ============================================================
# EXECUTION PRINCIPALE
# ============================================================

def main():
    print("\n===== COMPLIANCE COPILOT - GROQ GENERATION =====")
    print(f"Model: {MODEL}")

    print("\n[1] Chargement des documents...")

    documents = load_documents()

    selected = select_articles(
        documents,
        MAX_ARTICLES,
    )

    print(f"\n[2] Articles sélectionnés : {len(selected)}")
    print(
        f"Maximum de questions attendu : "
        f"{len(selected) * QUESTIONS_PER_ARTICLE}"
    )

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    completed = load_progress()

    question_count = sum(
        len(languages)
        for languages in completed.values()
    )

    print(f"Questions déjà générées : {question_count}")

    print("\n[3] Génération avec Groq...\n")

    for index, item in enumerate(selected, start=1):
        document = item["document"]
        article = item["article"]

        key = (
            document["document_id"],
            article["article_number"],
        )

        existing_languages = completed.get(key, set())

        if (
            document["language"] in existing_languages
            and "ar" in existing_languages
        ):
            print(
                f"[{index}/{len(selected)}] "
                f"Déjà traité : {key}"
            )
            continue

        print(
            f"[{index}/{len(selected)}] "
            f"{document['document_id']} - "
            f"Article {article['article_number']}",
            flush=True,
        )

        try:
            result = generate_questions(
                document,
                article,
            )

            generated = result.get("questions", [])
            valid_count = 0

            with OUTPUT_FILE.open(
                "a",
                encoding="utf-8",
            ) as output:

                for question in generated:
                    language = question["language"]

                    if language in existing_languages:
                        continue

                    if not validate_question(
                        question,
                        article,
                        document["language"],
                    ):
                        print(
                            f"  Passage invalide ({language}) : ignoré."
                        )
                        continue

                    record = {
                        "query_id": f"Q{question_count + 1:03d}",
                        "question": question["question"].strip(),
                        "answer": question["answer"].strip(),
                        "source": document["document_id"],
                        "article_number": article["article_number"],
                        "start_page": article["start_page"],
                        "end_page": article["end_page"],
                        "passage": question["passage"].strip(),
                        "language": language,
                    }

                    output.write(
                        json.dumps(
                            record,
                            ensure_ascii=False,
                        ) + "\n"
                    )

                    output.flush()

                    question_count += 1
                    valid_count += 1
                    existing_languages.add(language)

            completed[key] = existing_languages

            print(
                f"  Questions valides : {valid_count} "
                f"| Total : {question_count}",
                flush=True,
            )

        except Exception as error:
            print(
                f"  ERREUR sur cet article : {error}",
                flush=True,
            )

        time.sleep(0.3)

    print("\n===== GENERATION TERMINEE =====")
    print(f"Questions générées : {question_count}")
    print(f"Fichier : {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
