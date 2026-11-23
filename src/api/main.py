
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import Optional, List
import logging

from src.generation.rag_pipeline import RAGPipeline
from src.generation.ollama_generator import OllamaGenerator
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Compliance Copilot API",
    description="API RAG multilingue pour l'analyse juridique et réglementaire.",
    version="1.1.0"
)

pipeline = None


class AskRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=2000)
    languages: Optional[List[str]] = None
    document_ids: Optional[List[str]] = None
    laws: Optional[List[str]] = None


class HealthResponse(BaseModel):
    status: str
    service: str
    generator_configured: bool


def get_pipeline():
    global pipeline

    if pipeline is None:
        logger.info("Initialisation du pipeline RAG...")
        pipeline = RAGPipeline(generator=OllamaGenerator())

    return pipeline


@app.get("/", tags=["General"])
def root():
    return {
        "message": "Welcome to Compliance Copilot API",
        "docs": "/docs"
    }


@app.get("/health", response_model=HealthResponse, tags=["General"])
def health():
    return HealthResponse(
        status="ok",
        service="Compliance Copilot",
        generator_configured=(
            pipeline is not None and pipeline.generator is not None
        )
    )


@app.post("/ask", tags=["RAG"])
def ask(request: AskRequest):
    try:
        rag = get_pipeline()

        result = rag.answer(
            question=request.question,
            document_ids=request.document_ids,
            languages=request.languages,
            laws=request.laws
        )

        return result

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    except Exception:
        logger.exception("Erreur pendant le traitement de la question.")

        raise HTTPException(
            status_code=500,
            detail="Une erreur interne est survenue pendant le traitement."
        )
