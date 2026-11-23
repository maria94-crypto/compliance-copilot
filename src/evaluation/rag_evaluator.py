
import re

from src.generation.citation_validator import CitationValidator


class RAGEvaluator:
    """
    Évalue les réponses du RAG à partir de métriques vérifiables
    sans modèle de langage externe.
    """

    CITATION_PATTERN = re.compile(r"\[(S\d+)\]", re.IGNORECASE)
    SENTENCE_PATTERN = re.compile(r"[^.!?؟]+[.!?؟]?", re.UNICODE)

    def __init__(self, citation_validator=None):
        self.citation_validator = citation_validator or CitationValidator()

    @staticmethod
    def _get_source_id(source):
        return source.get("source_id")

    @staticmethod
    def _get_article_number(source):
        metadata = source.get("metadata", {})
        return source.get("article_number") or metadata.get("article_number")

    def evaluate(
        self,
        answer,
        sources,
        validation=None,
        expected_articles=None
    ):
        """
        Args:
            answer: réponse générée par le RAG.
            sources: liste des sources utilisées pour construire le contexte.
            validation: résultat facultatif du CitationValidator.
            expected_articles: liste facultative des articles attendus.

        Returns:
            Rapport contenant les métriques et les détails de validation.
        """

        answer = answer or ""
        sources = sources or []

        if validation is None:
            validation = self.citation_validator.validate(answer, sources)

        # 1. Extraction des citations présentes dans la réponse
        cited_ids = self.CITATION_PATTERN.findall(answer)
        cited_ids = [citation.upper() for citation in cited_ids]

        unique_cited_ids = set(cited_ids)

        # 2. Vérification des identifiants de sources
        available_ids = {
            self._get_source_id(source)
            for source in sources
            if self._get_source_id(source)
        }

        valid_ids = unique_cited_ids.intersection(available_ids)
        invalid_ids = unique_cited_ids.difference(available_ids)

        citation_precision = (
            len(valid_ids) / len(unique_cited_ids)
            if unique_cited_ids else 0.0
        )

        source_utilization = (
            len(valid_ids) / len(available_ids)
            if available_ids else 0.0
        )

        # 3. Pourcentage de phrases contenant au moins une citation.
        sentences = [
            sentence.strip()
            for sentence in self.SENTENCE_PATTERN.findall(answer)
            if sentence.strip()
        ]

        cited_sentences = sum(
            1 for sentence in sentences
            if self.CITATION_PATTERN.search(sentence)
        )

        sentence_citation_rate = (
            cited_sentences / len(sentences)
            if sentences else 0.0
        )

        # 4. Cohérence des références aux articles
        article_mismatches = validation.get("article_mismatches", [])
        unverifiable_refs = validation.get("unverifiable_refs", [])

        article_reference_consistency = (
            1.0 if not article_mismatches else 0.0
        )

        # 5. Rappel des articles attendus dans les sources récupérées
        expected_article_recall = None

        if expected_articles is not None:
            retrieved_articles = {
                str(self._get_article_number(source)).strip()
                for source in sources
                if self._get_article_number(source) is not None
            }

            expected = {
                str(article).strip()
                for article in expected_articles
            }

            expected_article_recall = (
                len(expected.intersection(retrieved_articles)) / len(expected)
                if expected else 0.0
            )

        # 6. Rapport final
        metrics = {
            "citation_precision": round(citation_precision, 4),
            "source_utilization": round(source_utilization, 4),
            "sentence_citation_rate": round(sentence_citation_rate, 4),
            "article_reference_consistency": round(
                article_reference_consistency, 4
            ),
            "expected_article_recall": (
                round(expected_article_recall, 4)
                if expected_article_recall is not None else None
            ),
            "faithfulness": None,
            "answer_relevancy": None
        }

        return {
            "is_valid": bool(validation.get("is_valid", False)),
            "answer_length": len(answer),
            "source_count": len(sources),
            "citation_count": len(cited_ids),
            "unique_citation_count": len(unique_cited_ids),
            "valid_citations": sorted(valid_ids),
            "invalid_citations": sorted(invalid_ids),
            "article_mismatches": article_mismatches,
            "unverifiable_article_refs": unverifiable_refs,
            "validation": validation,
            "metrics": metrics
        }
