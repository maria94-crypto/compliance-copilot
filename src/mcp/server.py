import re
from typing import Any
import sys
from contextlib import redirect_stdout
from mcp.server import MCPServer
from qdrant_client.models import Filter, FieldCondition, MatchValue
from src.generation.rag_pipeline import RAGPipeline
from src.generation.ollama_generator import OllamaGenerator
from src.retrieval.search_engine import QdrantLegalSearchEngine


# ---------------------------------------------------------
# Configuration
# ---------------------------------------------------------

mcp = MCPServer(
    "Compliance Copilot",
    instructions=(
        "Serveur MCP de recherche juridique. "
        "Il permet de rechercher des passages dans la loi tunisienne "
        "2004-63, le RGPD et l'AI Act européen. "
        "Les résultats doivent être interprétés avec prudence : "
        "ils ne constituent pas un avis juridique."
    ),
)

COLLECTION_NAME = "compliance_legal_chunks"

# Documents disponibles dans la collection
AVAILABLE_DOCUMENTS = [
    "TN_2004_63_FR",
    "EU_GDPR_FR",
    "EU_GDPR_EN",
    "EU_AI_ACT_FR",
    "EU_AI_ACT_FR_CURRENT",
    "EU_AI_ACT_EN",
    "EU_AI_ACT_EN_CURRENT",
]

_engine = None
_pipeline = None


def get_pipeline() -> RAGPipeline:
    """Initialise le pipeline RAG une seule fois."""
    global _pipeline

    if _pipeline is None:
        with redirect_stdout(sys.stderr):
            _pipeline = RAGPipeline(
                generator=OllamaGenerator()
            )

    return _pipeline

def get_engine() -> QdrantLegalSearchEngine:
    """Initialise le moteur une seule fois sans polluer stdout."""
    global _engine

    if _engine is None:
        with redirect_stdout(sys.stderr):
            _engine = QdrantLegalSearchEngine()

    return _engine


def normalize_article_number(value: str) -> str:
    """Normalise les références d'articles, notamment l'article premier."""
    value = value.strip().casefold()

    if value in {"1", "1er", "1ère", "premier", "première"}:
        return "1"

    return re.sub(r"[^a-z0-9]", "", value)


def article_number_matches(stored: Any, requested: str) -> bool:
    if stored is None:
        return False

    return (
        normalize_article_number(str(stored))
        == normalize_article_number(requested)
    )


def extract_result(result: dict) -> dict:
    """Prépare un résultat de recherche lisible par le client MCP."""
    metadata = result.get("metadata") or {}

    return {
        "chunk_id": result.get("chunk_id"),
        "document_id": result.get("document_id"),
        "article_number": metadata.get("article_number"),
        "article_title": metadata.get("article_title"),
        "law": metadata.get("law"),
        "language": metadata.get("language"),
        "document_status": metadata.get("document_status"),
        "start_page": metadata.get("start_page"),
        "end_page": metadata.get("end_page"),
        "score": result.get("score"),
        "text": result.get("text"),
    }


# ---------------------------------------------------------
# TOOL 1 : Recherche juridique
# ---------------------------------------------------------

@mcp.tool()
def search_law(
    question: str,
    top_k: int = 5,
    document_ids: list[str] | None = None,
    languages: list[str] | None = None,
    laws: list[str] | None = None,
) -> dict:
    """
    Recherche des passages juridiques pertinents dans la base documentaire.

    Utiliser ce tool pour trouver les articles et passages qui répondent
    à une question sur la protection des données ou l'intelligence
    artificielle.

    Documents disponibles :
    TN_2004_63_FR, EU_GDPR_FR, EU_GDPR_EN,
    EU_AI_ACT_FR, EU_AI_ACT_FR_CURRENT,
    EU_AI_ACT_EN, EU_AI_ACT_EN_CURRENT.

    Langues disponibles : fr, en.
    """
    if not question or not question.strip():
        return {"error": "La question ne peut pas être vide."}

    if not 1 <= top_k <= 20:
        return {"error": "top_k doit être compris entre 1 et 20."}

    if document_ids:
        unknown = [
            doc for doc in document_ids
            if doc not in AVAILABLE_DOCUMENTS
        ]
        if unknown:
            return {
                "error": "Document(s) inconnu(s).",
                "unknown_documents": unknown,
                "available_documents": AVAILABLE_DOCUMENTS,
            }

    engine = get_engine()

    results = engine.search(
        question=question,
        top_k=top_k,
        document_ids=document_ids,
        languages=languages,
        laws=laws,
    )

    return {
        "question": question,
        "retrieval_strategy": "dense_bge_m3",
        "result_count": len(results),
        "results": [extract_result(item) for item in results],
    }


# ---------------------------------------------------------
# TOOL 2 : Récupération d'un article précis
# ---------------------------------------------------------

@mcp.tool()
def get_article(
    document_id: str,
    article_number: str,
) -> dict:
    """
    Récupère le contenu d'un article juridique précis.

    document_id doit être l'un des identifiants disponibles :
    TN_2004_63_FR, EU_GDPR_FR, EU_GDPR_EN,
    EU_AI_ACT_FR, EU_AI_ACT_FR_CURRENT,
    EU_AI_ACT_EN, EU_AI_ACT_EN_CURRENT.

    article_number accepte par exemple "5", "13", "1" ou "premier".
    """
    if document_id not in AVAILABLE_DOCUMENTS:
        return {
            "error": "Document inconnu.",
            "available_documents": AVAILABLE_DOCUMENTS,
        }

    if not article_number or not article_number.strip():
        return {"error": "Le numéro de l'article est obligatoire."}

    engine = get_engine()

    scroll_filter = Filter(
        must=[
            FieldCondition(
                key="document_id",
                match=MatchValue(value=document_id),
            )
        ]
    )

    all_points = []
    offset = None

    # Récupération de tous les chunks du document
    while True:
        points, next_offset = engine.client.scroll(
            collection_name=COLLECTION_NAME,
            scroll_filter=scroll_filter,
            limit=256,
            offset=offset,
            with_payload=True,
            with_vectors=False,
        )

        all_points.extend(points)

        if next_offset is None:
            break

        offset = next_offset

    matching_points = []

    for point in all_points:
        payload = point.payload or {}
        metadata = payload.get("metadata") or {}

        if metadata.get("content_type") != "article":
            continue

        if article_number_matches(
            metadata.get("article_number"),
            article_number,
        ):
            matching_points.append({
                "chunk_id": payload.get("chunk_id"),
                "article_number": metadata.get("article_number"),
                "article_title": metadata.get("article_title"),
                "language": metadata.get("language"),
                "start_page": metadata.get("start_page"),
                "end_page": metadata.get("end_page"),
                "text": payload.get("text", ""),
            })

    matching_points.sort(
        key=lambda item: item.get("chunk_id") or ""
    )

    if not matching_points:
        return {
            "found": False,
            "document_id": document_id,
            "requested_article": article_number,
            "message": "Aucun article correspondant trouvé.",
        }

    return {
        "found": True,
        "document_id": document_id,
        "article_number": matching_points[0]["article_number"],
        "article_title": matching_points[0]["article_title"],
        "chunk_count": len(matching_points),
        "chunks": matching_points,
    }

# ---------------------------------------------------------
# TOOL 3 : Comparaison des juridictions
# ---------------------------------------------------------

@mcp.tool()
def compare_jurisdictions(
    question: str,
    languages: list[str] | None = None,
) -> dict:
    """
    Compare les dispositions juridiques tunisiennes et européennes
    concernant une question de protection des données ou d'intelligence
    artificielle.

    Recherche dans :
    - Loi organique tunisienne 2004-63
    - RGPD européen
    - AI Act européen

    Fournit une analyse comparative fondée sur les sources retrouvées.
    Garantit qu'au moins une source de chaque juridiction demandée
    est présente dans le contexte de génération.
    """
    pipeline = get_pipeline()

    # Use canonical aliases accepted by LAW_ALIASES
    laws = ["TN_2004_63", "GDPR", "EU_AI_ACT"]

    result = pipeline.answer_comparative(
        question=question,
        languages=languages,
        laws=laws,
    )

    return {
        "tool": "compare_jurisdictions",
        "question": question,
        "jurisdictions_requested": laws,
        "jurisdictions_covered": result.get("laws_covered", []),
        "result": result,
    }


# ---------------------------------------------------------
# TOOL 4 : Vérification de conformité d'une clause
# ---------------------------------------------------------

@mcp.tool()
def check_clause_compliance(
    clause: str,
    jurisdictions: list[str] | None = None,
    languages: list[str] | None = None,
) -> dict:
    """
    Analyse une clause contractuelle et identifie les risques de
    non-conformité par rapport aux juridictions demandées.

    Si plusieurs juridictions sont demandées, utilise un retrieval
    équilibré pour garantir la représentation de chacune.
    """
    pipeline = get_pipeline()

    if jurisdictions is None:
        jurisdictions = ["TN_2004_63", "GDPR", "EU_AI_ACT"]

    # Build the question once
    question = (
        "Analyse la clause suivante au regard du droit applicable "
        "et identifie les risques de non-conformité, les obligations "
        "violées, les exceptions éventuelles et les informations "
        "manquantes. Cite précisément les articles applicables.\n\n"
        f"CLAUSE :\n{clause}"
    )

    # Multi-jurisdiction → use comparative path; single → standard path
    if len(jurisdictions) > 1:
        result = pipeline.answer_comparative(
            question=question,
            languages=languages,
            laws=jurisdictions,
        )
    else:
        result = pipeline.answer(
            question=question,
            languages=languages,
            laws=jurisdictions,
        )

    return {
        "tool": "check_clause_compliance",
        "jurisdictions": jurisdictions,
        "jurisdictions_covered": result.get("laws_covered", []),
        "result": result,
        "disclaimer": (
            "Cette analyse est indicative et ne remplace pas "
            "une consultation juridique."
        ),
    }

# ---------------------------------------------------------
# Démarrage du serveur
# ---------------------------------------------------------

if __name__ == "__main__":
    mcp.run()
    