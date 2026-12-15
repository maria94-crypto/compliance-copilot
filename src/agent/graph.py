"""Agent LangGraph de Compliance Copilot.

Graphe : route → retrieve (par juridiction) → build_context → generate
         → verify_citations → (regenerate si citations invalides) → finalize

Les nœuds réutilisent les composants existants du RAGPipeline
(AdaptiveRetriever, ContextBuilder, générateur, CitationValidator,
ResponseFormatter) : aucune nouvelle logique de recherche.
"""

import time
from typing import Any, Dict, List, Optional, TypedDict

from langgraph.graph import END, StateGraph

from src.agent.routing import (
    DOCUMENT_STATUS_BY_LAW, LANGUAGES_BY_LAW, route_question,
)

STRICT_CITATION_REMINDER = (
    "\n\nRAPPEL IMPORTANT : la réponse précédente contenait des citations "
    "invalides ou non étayées. Chaque affirmation doit être suivie de la "
    "citation de sa source au format [S1], [S2]… Utilise uniquement les "
    "identifiants de sources et les numéros d'articles présents dans le "
    "contexte. Si l'information n'y figure pas, dis-le explicitement."
)

COMPARISON_INSTRUCTIONS = (
    "\n\nINSTRUCTIONS DE COMPARAISON :\n"
    "Juridictions demandées : {laws}.\n"
    "Structure la réponse avec une section distincte pour chaque juridiction.\n"
    "Utilise uniquement les articles présents dans les sources fournies.\n"
    "Si les sources ne permettent pas de répondre pour une juridiction, "
    "indique-le explicitement.\n"
    "Termine par les points communs et les divergences.\n"
)


class AgentState(TypedDict, total=False):
    question: str
    laws: Optional[List[str]]
    languages: Optional[List[str]]
    document_ids: Optional[List[str]]
    max_retries: int
    # rempli par les nœuds
    route: Dict[str, Any]
    retrieval_results: List[Dict[str, Any]]
    context: str
    sources: List[Dict[str, Any]]
    token_count: int
    answer: Optional[str]
    validation: Dict[str, Any]
    attempts: int
    trace: List[str]
    result: Dict[str, Any]


def build_agent(pipeline):
    """Construit et compile le graphe à partir d'un RAGPipeline existant."""
    p = pipeline

    def route(state: AgentState):
        r = route_question(state["question"], laws=state.get("laws"))
        return {"route": r, "attempts": 0,
                "trace": [f"route: mode={r['mode']} laws={r['laws']} lang={r['language']}"]}

    def retrieve(state: AgentState):
        r = state["route"]
        if r["mode"] == "comparative":
            results = p.retriever.multi_law_search(
                question=state["question"],
                laws=r["laws"],
                top_k=max(p.top_k, 2 * len(r["laws"])),
                document_ids=state.get("document_ids"),
                languages=state.get("languages"),
                languages_by_law=None if state.get("languages") else LANGUAGES_BY_LAW[r["language"]],
                content_types=["article"],
                document_status_by_law=DOCUMENT_STATUS_BY_LAW,
            )
        else:
            results = p.retriever.search(
                state["question"],
                top_k=p.top_k,
                document_ids=state.get("document_ids"),
                languages=state.get("languages"),
                laws=r["laws"],
            )
        laws_found = sorted({x.get("_retrieved_for_law") or (x.get("metadata") or {}).get("law") or "?"
                             for x in results})
        return {"retrieval_results": results,
                "trace": state["trace"] + [f"retrieve: {len(results)} passages ({', '.join(laws_found)})"]}

    def build_context(state: AgentState):
        data = p.context_builder.build_context(state["retrieval_results"])
        return {"context": data.get("context", ""), "sources": data["sources"],
                "token_count": data.get("token_count", 0),
                "trace": state["trace"] + [f"context: {len(data['sources'])} sources"]}

    def has_context(state: AgentState):
        return "generate" if state["sources"] and state["context"].strip() else "finalize"

    def generate(state: AgentState):
        r = state["route"]
        question = state["question"]
        if r["mode"] == "comparative":
            question += COMPARISON_INSTRUCTIONS.format(laws=", ".join(r["laws"]))
        if state["attempts"] > 0:
            question += STRICT_CITATION_REMINDER
        t0 = time.time()
        answer = p.generator.generate(question=question, context=state["context"],
                                      sources=state["sources"])
        return {"answer": answer, "attempts": state["attempts"] + 1,
                "trace": state["trace"] + [f"generate: tentative {state['attempts'] + 1} "
                                           f"({time.time() - t0:.1f}s)"]}

    def verify_citations(state: AgentState):
        v = p.citation_validator.validate(answer=state["answer"], sources=state["sources"])
        ok = v.get("is_valid", False) and not v.get("unsupported_claims")
        return {"validation": v,
                "trace": state["trace"] + [f"verify_citations: {'OK' if ok else 'avertissement'}"]}

    def should_retry(state: AgentState):
        v = state["validation"]
        ok = v.get("is_valid", False) and not v.get("unsupported_claims")
        if ok or state["attempts"] > state.get("max_retries", 1):
            return "finalize"
        return "generate"

    def finalize(state: AgentState):
        r = state["route"]
        sources = state.get("sources", [])
        answer = state.get("answer")
        if answer is None:
            status = "no_context"
        else:
            v = state["validation"]
            status = ("completed" if v.get("is_valid", False) and not v.get("unsupported_claims")
                      else "citation_warning")
        result = p.response_formatter.format_response(
            question=state["question"], answer=answer, sources=sources, status=status,
            **({"citation_validation": state["validation"]} if answer is not None else {}))
        result.update({
            "mode": r["mode"],
            "route": r,
            "laws_covered": sorted({s.get("law") for s in sources if s.get("law")}),
            "retrieval_count": len(state.get("retrieval_results", [])),
            "generation_attempts": state.get("attempts", 0),
            "agent_trace": state["trace"] + [f"finalize: {status}"],
        })
        return {"result": result}

    g = StateGraph(AgentState)
    for name, fn in [("route", route), ("retrieve", retrieve), ("build_context", build_context),
                     ("generate", generate), ("verify_citations", verify_citations),
                     ("finalize", finalize)]:
        g.add_node(name, fn)
    g.set_entry_point("route")
    g.add_edge("route", "retrieve")
    g.add_edge("retrieve", "build_context")
    g.add_conditional_edges("build_context", has_context,
                            {"generate": "generate", "finalize": "finalize"})
    g.add_edge("generate", "verify_citations")
    g.add_conditional_edges("verify_citations", should_retry,
                            {"generate": "generate", "finalize": "finalize"})
    g.add_edge("finalize", END)
    return g.compile()


class ComplianceAgent:
    """Façade simple : agent.run(question, ...) -> dict (même format que /ask)."""

    def __init__(self, pipeline, max_retries=1):
        if pipeline.generator is None:
            raise ValueError("L'agent nécessite un générateur LLM configuré.")
        self.graph = build_agent(pipeline)
        self.max_retries = max_retries

    def run(self, question, laws=None, languages=None, document_ids=None):
        if not isinstance(question, str) or not question.strip():
            raise ValueError("La question ne peut pas être vide.")
        state = self.graph.invoke({
            "question": question.strip(), "laws": laws, "languages": languages,
            "document_ids": document_ids, "max_retries": self.max_retries,
        })
        return state["result"]

    def mermaid(self):
        """Diagramme du graphe (pour le rapport)."""
        return self.graph.get_graph().draw_mermaid()
