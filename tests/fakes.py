"""Faux composants du pipeline : tests rapides, sans Qdrant, BGE-M3 ni LLM."""


class FakeRetriever:
    def __init__(self, results=None):
        self.calls = []
        self.results = results if results is not None else [
            {"chunk_id": "c1", "document_id": "EU_GDPR_FR", "text": "Article 6. Licéité du traitement...",
             "score": 0.9, "metadata": {"law": "GDPR", "article_number": "6", "language": "fr"}},
            {"chunk_id": "c2", "document_id": "TN_2004_63_FR", "text": "Art. 27. Consentement...",
             "score": 0.8, "metadata": {"law": "Loi organique 2004-63", "article_number": "27", "language": "fr"}},
        ]

    def search(self, question, top_k=5, **kw):
        self.calls.append(("search", question, kw))
        return self.results[:top_k]

    def multi_law_search(self, question, laws, top_k=5, **kw):
        self.calls.append(("multi_law_search", question, {"laws": laws, **kw}))
        return [dict(r, _retrieved_for_law=r["metadata"]["law"]) for r in self.results[:top_k]]


class FakeContextBuilder:
    def build_context(self, results):
        sources = [{"source_id": f"S{i}", "document_id": r["document_id"], "law": r["metadata"]["law"],
                    "article_number": r["metadata"]["article_number"], "text": r["text"]}
                   for i, r in enumerate(results, 1)]
        return {"sources": sources, "context": "\n".join(f"[{s['source_id']}] {s['text']}" for s in sources),
                "token_count": 42}


class FakeGenerator:
    def __init__(self, answers):
        self.answers = list(answers)
        self.prompts = []

    def generate(self, question, context, sources):
        self.prompts.append(question)
        return self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]


class FakeValidator:
    """Valide si la réponse contient [S1] et pas [S9]."""

    def validate(self, answer, sources):
        ok = "[S1]" in answer and "[S9]" not in answer
        return {"is_valid": ok, "unsupported_claims": [] if ok else ["claim"]}


class FakeFormatter:
    def format_response(self, question, answer, sources, status, citation_validation=None):
        return {"question": question, "answer": answer, "sources": sources, "status": status,
                "citation_validation": citation_validation}


class FakePipeline:
    def __init__(self, answers=("Réponse [S1].",), results=None):
        self.retriever = FakeRetriever(results)
        self.context_builder = FakeContextBuilder()
        self.generator = FakeGenerator(answers)
        self.citation_validator = FakeValidator()
        self.response_formatter = FakeFormatter()
        self.top_k = 5
