
from collections import Counter
import re
import unicodedata

from sqlalchemy import text


class CitationValidator:
    """
    Vérifie la traçabilité des citations et la cohérence
    des références aux articles juridiques.

    La vérification lexicale est indicative :
    elle ne constitue pas une validation sémantique ou juridique.
    """

    CITATION_PATTERN = re.compile(
        r"\[(S\d+)\]",
        re.IGNORECASE
    )

    ARTICLE_PATTERN = re.compile(
        r"\b(?:article|art\.?)\s*(?:n[°ºo]\s*)?"
        r"(\d+[a-z]?|premier|first)\b",
        re.IGNORECASE
    )

    STOPWORDS = {
        "le", "la", "les", "un", "une", "des", "du", "de",
        "dans", "par", "pour", "sur", "avec", "sans", "et",
        "ou", "au", "aux", "ce", "cette", "ces", "son",
        "sa", "ses", "leur", "leurs", "qui", "que", "est",
        "sont", "doit", "doivent", "peut", "peuvent",
        "être", "avoir", "fait", "faire", "ainsi",
        "notamment", "également", "conformément",
        "selon", "prévu", "prévue", "prévus", "prévues",
        "article", "articles", "art", "données",
        "personnelles", "personnel"
    }

    def _normalize_article(self, value):
        if value is None:
            return None

        value = str(value).strip().casefold()

        if value in ("premier", "first"):
            return "1"

        value = re.sub(r"^(?:art\.?|article)\s*", "", value)
        return value

    def _split_sentences(self, text):
            # Les espaces Unicode sont normalisés pour gérer les citations
        # séparées du texte par des espaces insécables.
           text = re.sub(r"\s+", " ", text).strip()

        # Une citation [S1] après un point reste attachée à sa phrase.
           return [
            sentence.strip()
            for sentence in re.split(
                r"(?<=[.!?])\s+(?!\[S\d+\])",
                text
            )
            if sentence.strip()
        ]

    def _source_mentions_article(self, article, source):
        source_text = source.get("text", "")

        if not isinstance(source_text, str):
            return False

        mentioned_articles = [
            self._normalize_article(value)
            for value in self.ARTICLE_PATTERN.findall(source_text)
        ]

        return article in mentioned_articles

    def _normalize_text(self, text):
        text = unicodedata.normalize("NFKD", text.casefold())
        text = "".join(
            char for char in text
            if not unicodedata.combining(char)
        )
        return text

    def _extract_keywords(self, text):
        normalized = self._normalize_text(text)

        words = re.findall(r"\b[a-z0-9]{3,}\b", normalized)

        return {
            word for word in words
            if word not in self.STOPWORDS
            and not word.isdigit()
     }

    def _check_lexical_support(self, sentence, sources):
        """
        Estime le recouvrement lexical entre une affirmation
        et les sources citées.

        Ce contrôle est indicatif et ne prouve pas l'entailment.
        """

        claim_keywords = self._extract_keywords(sentence)

        if len(claim_keywords) < 2:
            return {
                "status": "insufficient_text",
                "overlap": 0.0,
                "matched_keywords": []
            }

        best_score = 0.0
        best_matches = []

        for source in sources:
            source_text = source.get("text", "")

            if not isinstance(source_text, str):
                continue

            source_keywords = self._extract_keywords(source_text)

            if not source_keywords:
                continue

            matched = claim_keywords.intersection(source_keywords)
            score = len(matched) / len(claim_keywords)

            if score > best_score:
                best_score = score
                best_matches = sorted(matched)

        if best_score >= 0.5:
            status = "lexically_supported"
        elif best_score >= 0.2:
            status = "partial_support"
        else:
            status = "low_lexical_support"

        return {
            "status": status,
            "overlap": round(best_score, 3),
            "matched_keywords": best_matches
        }

    def validate(self, answer, sources):
        if not isinstance(answer, str):
            raise TypeError("answer doit être une chaîne de caractères.")

        if not isinstance(sources, list):
            raise TypeError("sources doit être une liste.")

        source_map = {}

        for source in sources:
            if not isinstance(source, dict):
                continue

            source_id = source.get("source_id")

            if isinstance(source_id, str) and source_id:
                source_map[source_id.upper()] = source

        citations = [
            citation.upper()
            for citation in self.CITATION_PATTERN.findall(answer)
        ]

        citation_counts = Counter(citations)
        unique_citations = list(dict.fromkeys(citations))

        valid_citations = [
            citation for citation in unique_citations
            if citation in source_map
        ]

        invalid_citations = [
            citation for citation in unique_citations
            if citation not in source_map
        ]

        unused_sources = [
            source_id for source_id in source_map
            if source_id not in unique_citations
        ]

        article_references = []
        article_mismatches = []
        unverifiable_references = []
        unsupported_claims = []
        sentence_checks = []

        for sentence in self._split_sentences(answer):

            cited_ids = list(dict.fromkeys(
                citation.upper()
                for citation in self.CITATION_PATTERN.findall(sentence)
            ))

            clean_sentence = self.CITATION_PATTERN.sub(
                "",
                sentence
            ).strip()

            available_sources = [
                source_map[citation]
                for citation in cited_ids
                if citation in source_map
            ]

            # Vérification des références aux articles.
            articles = self.ARTICLE_PATTERN.findall(sentence)

            for article in articles:
                normalized_article = self._normalize_article(article)

                reference = {
                    "article": normalized_article,
                    "citations": cited_ids,
                    "status": None
                }

                if not cited_ids:
                    reference["status"] = "missing_citation"
                    unverifiable_references.append(reference)

                elif not available_sources:
                    reference["status"] = "invalid_citation"
                    unverifiable_references.append(reference)

                else:
                    matching_sources = [
                        source for source in available_sources
                        if self._normalize_article(
                            source.get("article_number")
                        ) == normalized_article
                    ]

                    if matching_sources:
                        reference["status"] = "verified"

                    else:
                        cross_reference_sources = [
                            source for source in available_sources
                            if self._source_mentions_article(
                                normalized_article,
                                source
                            )
                        ]

                        if cross_reference_sources:
                            reference["status"] = "cross_reference"

                        else:
                            known_articles = [
                                self._normalize_article(
                                    source.get("article_number")
                                )
                                for source in available_sources
                                if source.get("article_number") is not None
                            ]

                            if known_articles:
                                reference["status"] = "mismatch"
                                reference["source_articles"] = known_articles
                                article_mismatches.append(reference)
                            else:
                                reference["status"] = "unverifiable"
                                unverifiable_references.append(reference)

                article_references.append(reference)

            # Contrôle lexical indicatif de chaque phrase.
            if not clean_sentence:
                continue

            if available_sources:
                lexical_check = self._check_lexical_support(
                    clean_sentence,
                    available_sources
                )

                sentence_check = {
                    "sentence": clean_sentence,
                    "citations": cited_ids,
                    **lexical_check
                }

                sentence_checks.append(sentence_check)

                if lexical_check["status"] in (
                    "low_lexical_support",
                    "partial_support"
                ):
                    unsupported_claims.append(sentence_check)

        duplicated_citations = [
            citation
            for citation, count in citation_counts.items()
            if count > 1
        ]

        return {
            "is_valid": (
                len(invalid_citations) == 0
                and len(article_mismatches) == 0
                and len(unverifiable_references) == 0
            ),
            "total_citations": len(citations),
            "unique_citations": len(unique_citations),
            "valid_citations": valid_citations,
            "invalid_citations": invalid_citations,
            "unused_sources": unused_sources,
            "duplicated_citations": duplicated_citations,
            "article_references": article_references,
            "article_mismatches": article_mismatches,
            "unverifiable_references": unverifiable_references,
            "sentence_checks": sentence_checks,
            "unsupported_claims": unsupported_claims
        }

