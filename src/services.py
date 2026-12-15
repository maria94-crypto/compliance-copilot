"""Instances partagées (chargées une seule fois par processus).

L'API FastAPI, le serveur MCP et l'agent LangGraph réutilisent le même
RAGPipeline : BGE-M3, BM25 et la connexion Qdrant ne sont chargés qu'une fois.
"""

import contextlib
import sys
import threading

_lock = threading.Lock()
_pipeline = None


@contextlib.contextmanager
def quiet_stdout():
    """Redirige les print() vers stderr.

    Indispensable pour le serveur MCP (transport stdio) : tout texte écrit
    sur stdout casserait le protocole JSON-RPC.
    """
    with contextlib.redirect_stdout(sys.stderr):
        yield


def get_pipeline(with_generator=True):
    """Retourne le RAGPipeline partagé (initialisation paresseuse)."""
    global _pipeline
    with _lock:
        if _pipeline is None:
            from src.generation.rag_pipeline import RAGPipeline

            generator = None
            if with_generator:
                from src.generation.ollama_generator import OllamaGenerator
                generator = OllamaGenerator()

            import os
            from src.retrieval.adaptive_retriever import AdaptiveRetriever

            use_reranker = os.getenv("COMPLIANCE_USE_RERANKER", "0") == "1"
            with quiet_stdout():
                retriever = AdaptiveRetriever(use_reranker=use_reranker)
                _pipeline = RAGPipeline(retriever=retriever, generator=generator)
    return _pipeline


def get_retriever():
    return get_pipeline().retriever


def get_qdrant_client():
    """Client Qdrant déjà ouvert par le moteur dense (pas de 2e connexion)."""
    return get_retriever().engine.dense_engine.client
