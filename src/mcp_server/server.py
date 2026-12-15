"""Serveur MCP de Compliance Copilot (transport stdio).

Outils :
  - search_law              recherche d'articles (sans LLM)
  - get_article             texte complet d'un article (sans LLM)
  - compare_jurisdictions   comparaison Tunisie / UE avec citations (LLM)
  - check_clause_compliance vérification d'une clause contractuelle (LLM)

Lancement (depuis la racine du projet) :
    python -m src.mcp_server.server
Test : python scripts/mcp_client_demo.py
"""

import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from mcp.server.fastmcp import FastMCP  # noqa: E402

from src.services import get_pipeline, get_qdrant_client, quiet_stdout  # noqa: E402

COLLECTION_NAME = "compliance_legal_chunks"
DISCLAIMER = "Information juridique générée automatiquement : ceci n'est pas un avis juridique."
KNOWN_DOCUMENTS = [
    "TN_2004_63_FR", "EU_GDPR_FR", "EU_GDPR_EN", "EU_AI_ACT_FR", "EU_AI_ACT_EN",
    "EU_AI_ACT_FR_CURRENT", "EU_AI_ACT_EN_CURRENT",
]

mcp = FastMCP("compliance-copilot")


def _meta(item):
    payload_meta = item.get("metadata") or {}
    return {
        "document_id": item.get("document_id"),
        "law": payload_meta.get("law") or item.get("law"),
        "article_number": payload_meta.get("article_number") or item.get("article_number"),
        "language": payload_meta.get("language") or item.get("language"),
        "content_type": payload_meta.get("content_type"),
    }


def _short_sources(sources, max_chars=500):
    out = []
    for s in sources or []:
        out.append({
            "source_id": s.get("source_id"),
            "document_id": s.get("document_id"),
            "law": s.get("law"),
            "article_number": s.get("article_number") or (s.get("metadata") or {}).get("article_number"),
            "excerpt": (s.get("text") or "")[:max_chars],
        })
    return out


@mcp.tool()
def search_law(query: str, laws: list[str] | None = None, languages: list[str] | None = None,
               document_ids: list[str] | None = None, top_k: int = 5) -> dict:
    """Recherche les articles de loi les plus pertinents (recherche adaptative BM25/dense/hybride).

    Args:
        query: question ou mots-clés (fr, en ou ar).
        laws: filtre optionnel parmi "TN_2004_63", "GDPR", "EU_AI_ACT".
        languages: filtre optionnel sur la langue des textes ("fr", "en").
        document_ids: filtre optionnel, ex. "EU_GDPR_FR", "TN_2004_63_FR".
        top_k: nombre de résultats (1-20).
    """
    top_k = max(1, min(int(top_k), 20))
    with quiet_stdout():
        results = get_pipeline().retriever.search(
            query, top_k=top_k, document_ids=document_ids, languages=languages, laws=laws)
    return {
        "query": query,
        "count": len(results),
        "results": [
            {**_meta(r),
             "chunk_id": r.get("chunk_id"),
             "score": round(float(r.get("rrf_score") or r.get("score") or 0.0), 4),
             "strategy": r.get("adaptive_strategy"),
             "text": r.get("text", "")[:1500]}
            for r in results
        ],
    }


def _article_matches(value, wanted):
    if value is None:
        return False
    norm = lambda x: re.sub(r"^(article|art\.?)\s*", "", str(x).strip(), flags=re.I).lower()  # noqa: E731
    return norm(value) == norm(wanted)


@mcp.tool()
def get_article(document_id: str, article_number: str) -> dict:
    """Retourne le texte complet d'un article (tous ses chunks, dans l'ordre).

    Args:
        document_id: un de "TN_2004_63_FR", "EU_GDPR_FR", "EU_GDPR_EN", "EU_AI_ACT_FR",
            "EU_AI_ACT_EN", "EU_AI_ACT_FR_CURRENT", "EU_AI_ACT_EN_CURRENT".
        article_number: numéro de l'article, ex. "6", "1", "premier" ou "Article 5".
    """
    from qdrant_client.models import FieldCondition, Filter, MatchValue

    if document_id not in KNOWN_DOCUMENTS:
        return {"error": f"document_id inconnu : {document_id}", "valid_document_ids": KNOWN_DOCUMENTS}

    client = get_qdrant_client()
    flt = Filter(must=[FieldCondition(key="document_id", match=MatchValue(value=document_id))])
    points, offset = [], None
    while True:  # au plus quelques centaines de chunks par document
        batch, offset = client.scroll(COLLECTION_NAME, scroll_filter=flt, limit=256,
                                      offset=offset, with_payload=True, with_vectors=False)
        points.extend(batch)
        if offset is None:
            break

    chunks = []
    for pt in points:
        pl = pt.payload or {}
        meta = pl.get("metadata") or {}
        art = meta.get("article_number", pl.get("article_number"))
        if _article_matches(art, article_number):
            chunks.append(pl)

    if not chunks:
        return {"document_id": document_id, "article_number": article_number, "found": False,
                "message": "Article introuvable dans ce document."}

    def order(pl):
        meta = pl.get("metadata") or {}
        idx = meta.get("chunk_index", pl.get("chunk_index"))
        return (idx if isinstance(idx, int) else 10**6, str(pl.get("chunk_id")))

    chunks.sort(key=order)
    meta = chunks[0].get("metadata") or {}
    return {
        "document_id": document_id,
        "article_number": article_number,
        "found": True,
        "law": meta.get("law", chunks[0].get("law")),
        "language": meta.get("language", chunks[0].get("language")),
        "title": meta.get("article_title") or meta.get("title"),
        "pages": [meta.get("start_page"), meta.get("end_page")],
        "chunk_count": len(chunks),
        "text": "\n".join(c.get("text", "") for c in chunks),
    }


@mcp.tool()
def compare_jurisdictions(question: str, laws: list[str] | None = None) -> dict:
    """Compare plusieurs juridictions (Tunisie / UE) sur une question, avec citations d'articles.

    Args:
        question: la question juridique (fr, en ou ar).
        laws: au moins deux lois parmi "TN_2004_63", "GDPR", "EU_AI_ACT"
            (par défaut : TN_2004_63 et GDPR).
    """
    laws = laws or ["TN_2004_63", "GDPR"]
    if len(laws) < 2:
        return {"error": "Indiquez au moins deux lois à comparer."}
    with quiet_stdout():
        result = get_pipeline().answer_comparative(question=question, laws=laws)
    return {
        "question": question,
        "status": result.get("status"),
        "answer": result.get("answer"),
        "laws_requested": result.get("laws_requested"),
        "laws_covered": result.get("laws_covered"),
        "sources": _short_sources(result.get("sources")),
        "disclaimer": DISCLAIMER,
    }


@mcp.tool()
def check_clause_compliance(clause: str, laws: list[str] | None = None) -> dict:
    """Vérifie la conformité d'une clause contractuelle (loi 2004-63, RGPD, AI Act).

    Args:
        clause: texte de la clause.
        laws: lois de référence parmi "TN_2004_63", "GDPR", "EU_AI_ACT"
            (par défaut : détectées dans la clause, sinon TN_2004_63 + GDPR).
    """
    from src.compliance.clause_checker import ClauseChecker

    with quiet_stdout():
        result = ClauseChecker(get_pipeline()).check(clause, laws=laws)
    return {
        "verdict": result.get("verdict"),
        "status": result.get("status"),
        "analysis": result.get("answer"),
        "laws_checked": result.get("laws_checked"),
        "sources": _short_sources(result.get("sources")),
        "disclaimer": DISCLAIMER,
    }


def main():
    # Pré-chargement des modèles (logs sur stderr) pour que le 1er appel soit rapide.
    with quiet_stdout():
        get_pipeline()
    mcp.run()  # stdio


if __name__ == "__main__":
    main()
