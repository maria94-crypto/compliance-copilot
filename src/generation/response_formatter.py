
from datetime import datetime, timezone


class ResponseFormatter:
    """Standardise les réponses retournées par le pipeline RAG."""

    VALID_STATUSES = {
        "completed",
        "citation_warning",
        "awaiting_generator",
        "no_context",
        "error"
    }

    @staticmethod
    def format_response(
        question,
        answer=None,
        sources=None,
        status="completed",
        citation_validation=None,
        metrics=None,
        error=None
    ):
        if status not in ResponseFormatter.VALID_STATUSES:
            raise ValueError(f"Statut non reconnu : {status}")

        return {
            "question": question,
            "answer": answer,
            "sources": sources or [],
            "status": status,
            "citation_validation": citation_validation,
            "metrics": metrics or {},
            "error": error,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
