
from src.retrieval.adaptive_retriever import AdaptiveRetriever
from src.generation.context_builder import ContextBuilder
from src.generation.citation_validator import CitationValidator
from src.generation.response_formatter import ResponseFormatter


class RAGPipeline:

    def __init__(
        self,
        retriever=None,
        context_builder=None,
        generator=None,
        citation_validator=None,
        response_formatter=None,
        top_k=5
    ):
        self.retriever = retriever or AdaptiveRetriever()
        self.context_builder = context_builder or ContextBuilder()
        self.generator = generator
        self.citation_validator = citation_validator or CitationValidator()
        self.response_formatter = response_formatter or ResponseFormatter()
        self.top_k = top_k

    def answer(
        self,
        question,
        document_ids=None,
        languages=None,
        laws=None
    ):

        if not isinstance(question, str) or not question.strip():
            raise ValueError("La question ne peut pas être vide.")

        # 1. Retrieval
        retrieval_results = self.retriever.search(
            question,
            top_k=self.top_k,
            document_ids=document_ids,
            languages=languages,
            laws=laws
        )

        # 2. Construction du contexte
        context_data = self.context_builder.build_context(
            retrieval_results
        )

        sources = context_data["sources"]

        # 3. Aucun contexte disponible
        if not sources:
            result = self.response_formatter.format_response(
                question=question,
                answer=None,
                sources=[],
                status="no_context"
            )

            result["message"] = (
                "Aucune source juridique pertinente trouvée."
            )
            result["retrieval_count"] = len(retrieval_results)

            return result

        # 4. Générateur non configuré
        if self.generator is None:
            result = self.response_formatter.format_response(
                question=question,
                answer=None,
                sources=sources,
                status="awaiting_generator"
            )

            result["context"] = context_data["context"]
            result["message"] = "Aucun générateur LLM configuré."
            result["retrieval_count"] = len(retrieval_results)
            result["context_tokens"] = context_data["token_count"]

            return result

        # 5. Génération
        generated_answer = self.generator.generate(
            question=question,
            context=context_data["context"],
            sources=sources
        )

        # 6. Validation des citations
        validation = self.citation_validator.validate(
            answer=generated_answer,
            sources=sources
        )

        has_unsupported_claims = bool(
            validation.get("unsupported_claims", [])
        )

        status = (
             "completed"
             if validation["is_valid"] and not has_unsupported_claims
          else "citation_warning"
     )

        # 7. Formatage standardisé
        result = self.response_formatter.format_response(
            question=question,
            answer=generated_answer,
            sources=sources,
            status=status,
            citation_validation=validation
        )

        result["retrieval_count"] = len(retrieval_results)
        result["context_tokens"] = context_data["token_count"]
        result["unsupported_claims_count"] = len(
    validation.get("unsupported_claims", [])
)

        return result
