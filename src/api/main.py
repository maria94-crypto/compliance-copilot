from typing import List, Optional
import logging

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from src.services import get_pipeline as _get_shared_pipeline

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DISCLAIMER = (
    "Compliance Copilot fournit une information juridique générée automatiquement. "
    "Ceci n'est pas un avis juridique."
)

app = FastAPI(
    title="Compliance Copilot API",
    description="API RAG multilingue pour l'analyse juridique et réglementaire.",
    version="1.2.0",
)

pipeline = None
_agent = None
_clause_checker = None


class AskRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=2000)
    languages: Optional[List[str]] = None
    document_ids: Optional[List[str]] = None
    laws: Optional[List[str]] = None


class CompareRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=2000)
    laws: List[str] = Field(default_factory=lambda: ["TN_2004_63", "GDPR"], min_length=2)
    languages: Optional[List[str]] = None
    document_ids: Optional[List[str]] = None


class ClauseRequest(BaseModel):
    clause: str = Field(..., min_length=10, max_length=5000)
    laws: Optional[List[str]] = None
    languages: Optional[List[str]] = None
    document_ids: Optional[List[str]] = None


class HealthResponse(BaseModel):
    status: str
    service: str
    generator_configured: bool


def get_pipeline():
    global pipeline
    if pipeline is None:
        logger.info("Initialisation du pipeline RAG...")
        pipeline = _get_shared_pipeline()
    return pipeline


def get_agent():
    global _agent
    if _agent is None:
        from src.agent.graph import ComplianceAgent
        _agent = ComplianceAgent(get_pipeline())
    return _agent


def get_clause_checker():
    global _clause_checker
    if _clause_checker is None:
        from src.compliance.clause_checker import ClauseChecker
        _clause_checker = ClauseChecker(get_pipeline())
    return _clause_checker


def _run(fn):
    try:
        result = fn()
        if isinstance(result, dict):
            result.setdefault("disclaimer", DISCLAIMER)
        return result
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        logger.exception("Erreur pendant le traitement de la requête.")
        raise HTTPException(status_code=500,
                            detail="Une erreur interne est survenue pendant le traitement.")


@app.get("/", tags=["General"])
def root():
    return {"message": "Welcome to Compliance Copilot API", "docs": "/docs"}


@app.get("/health", response_model=HealthResponse, tags=["General"])
def health():
    return HealthResponse(
        status="ok",
        service="Compliance Copilot",
        generator_configured=(pipeline is not None and pipeline.generator is not None),
    )


@app.post("/ask", tags=["RAG"])
def ask(request: AskRequest):
    """RAG classique (baseline) : une recherche, une génération."""
    return _run(lambda: get_pipeline().answer(
        question=request.question, document_ids=request.document_ids,
        languages=request.languages, laws=request.laws))


@app.post("/agent", tags=["Agent"])
def agent(request: AskRequest):
    """Agent LangGraph : routage → recherche par juridiction → génération
    → vérification des citations (avec une régénération si nécessaire)."""
    return _run(lambda: get_agent().run(
        question=request.question, laws=request.laws,
        languages=request.languages, document_ids=request.document_ids))


@app.post("/compare", tags=["Agent"])
def compare(request: CompareRequest):
    """Comparaison multi-juridiction (Tunisie / UE)."""
    return _run(lambda: get_pipeline().answer_comparative(
        question=request.question, laws=request.laws,
        document_ids=request.document_ids, languages=request.languages))


@app.post("/check-clause", tags=["Agent"])
def check_clause(request: ClauseRequest):
    """Vérification de conformité d'une clause contractuelle."""
    return _run(lambda: get_clause_checker().check(
        clause=request.clause, laws=request.laws,
        languages=request.languages, document_ids=request.document_ids))
