
from src.retrieval.adaptive_retriever import AdaptiveRetriever
from src.generation.context_builder import ContextBuilder
from src.generation.citation_validator import CitationValidator
from src.generation.strict_citation_validator import StrictCitationValidator
from src.generation.response_formatter import ResponseFormatter
from src.utils.language_detector import detect_language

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
        # Par défaut : validation stricte (au moins une citation [Sx], identifiants existants).
        self.citation_validator = citation_validator or StrictCitationValidator(CitationValidator())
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
    
    def answer_comparative(
        self,
        question,
        laws,
        document_ids=None,
        languages=None,
        languages_by_law=None,
    ):
        """
        Réponse comparative multi-juridiction avec retrieval équilibré.
        """

        import time
        from datetime import datetime, timezone

        start_time = time.time()

        if not isinstance(question, str) or not question.strip():
            raise ValueError("La question ne peut pas être vide.")

        if not laws:
            raise ValueError(
                "laws ne peut pas être vide pour answer_comparative."
            )

        if self.generator is None:
            raise ValueError(
                "Aucun générateur LLM configuré."
            )
                # Détection automatique de la langue de la question
        detected_language = detect_language(question)

        # Respecter les langues explicitement fournies
        if languages is not None:
            languages_by_law = None
        else:
            language_mapping = {
                "fr": {
                    "Loi organique 2004-63": ["fr"],
                    "GDPR": ["fr"],
                    "AI_ACT": ["fr"],
                },
                "en": {
                    "Loi organique 2004-63": ["fr"],
                    "GDPR": ["en"],
                    "AI_ACT": ["en"],
                },
                "ar": {
                    "Loi organique 2004-63": ["fr"],
                    "GDPR": ["fr"],
                    "AI_ACT": ["fr"],
                },
            }

            languages_by_law = language_mapping[detected_language]

               # 1. Recherche équilibrée par juridiction
        retrieval_results = self.retriever.multi_law_search(
            question=question,
            laws=laws,
            top_k=self.top_k,
            document_ids=document_ids,
            languages=languages,
            languages_by_law=languages_by_law,
            content_types=["article"],
            document_status_by_law={
                "Loi organique 2004-63": "original",
                "GDPR": "official_text",
                "AI_ACT": "consolidated",
            },
        )

        # 2. Construction du contexte
        context_data = self.context_builder.build_context(retrieval_results)

        sources = context_data["sources"]
        context_text = context_data.get("context", "")

        if not sources or not context_text.strip():
            result = self.response_formatter.format_response(
                question=question,
                answer=None,
                sources=sources,
                status="no_context",
            )

            result.update({
                "laws_requested": list(laws),
                "laws_covered": [],
                "retrieval_count": len(retrieval_results),
                "mode": "comparative",
            })

            return result

        # 3. Instructions de comparaison
        laws_list = ", ".join(laws)

        comparative_instructions = (
            "\n\nINSTRUCTIONS DE COMPARAISON :\n"
            f"Juridictions demandées : {laws_list}.\n"
            "Structure la réponse avec une section distincte "
            "pour chaque juridiction.\n"
            "Utilise uniquement les articles présents dans "
            "les sources fournies.\n"
            "Si les sources ne permettent pas de répondre pour "
            "une juridiction, indique-le explicitement.\n"
            "Termine par les points communs et les divergences.\n"
        )

        enriched_question = question + comparative_instructions

        # 4. Génération avec les paramètres attendus
        generated_answer = self.generator.generate(
            question=enriched_question,
            context=context_text,
            sources=sources,
        )

        # 5. Validation des citations
        citation_validation = self.citation_validator.validate(
            answer=generated_answer,
            sources=sources,
        )

        has_unsupported_claims = bool(
            citation_validation.get("unsupported_claims", [])
        )

        status = (
            "completed"
            if citation_validation.get("is_valid", False)
            and not has_unsupported_claims
            else "citation_warning"
        )

        # 6. Formatage standardisé
        result = self.response_formatter.format_response(
            question=question,
            answer=generated_answer,
            sources=sources,
            status=status,
            citation_validation=citation_validation,
        )

        # 7. Métadonnées de comparaison
        laws_covered = sorted({
            source.get("law")
            for source in sources
            if source.get("law")
        })

        result.update({
            "laws_requested": list(laws),
            "laws_covered": laws_covered,
            "retrieval_count": len(retrieval_results),
            "elapsed_seconds": round(
                time.time() - start_time, 2
            ),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "mode": "comparative",
        })

        return result


