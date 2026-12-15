"""Vérification de conformité d'une clause contractuelle.

Réutilise les composants du RAGPipeline : recherche équilibrée par loi,
construction du contexte, génération et validation des citations.
"""

import re

from src.agent.routing import (
    AI_ACT, DOCUMENT_STATUS_BY_LAW, GDPR, LANGUAGES_BY_LAW, TN,
    detect_laws, detect_question_language,
)

VERDICTS = ["NON CONFORME", "PARTIELLEMENT CONFORME", "CONFORME", "INDÉTERMINÉ"]
VERDICT_RE = re.compile(
    r"VERDICT\s*[:：]\s*\**\s*(NON[\s-]CONFORME|PARTIELLEMENT[\s-]CONFORME|CONFORME|IND[ÉE]TERMIN[ÉE])",
    re.IGNORECASE,
)

CLAUSE_INSTRUCTIONS = """Tu es un assistant de conformité juridique.
Analyse la clause contractuelle ci-dessous au regard des textes suivants : {laws}.

Clause :
\"\"\"{clause}\"\"\"

Réponds en {language_name} avec la structure suivante :
1. Articles applicables : pour chaque texte, les articles pertinents avec leur citation [S1], [S2]…
2. Points conformes.
3. Risques ou manquements, chacun justifié par une citation [Sx].
4. Modifications recommandées de la clause.
Dernière ligne, exactement : VERDICT: CONFORME | PARTIELLEMENT CONFORME | NON CONFORME | INDÉTERMINÉ
Utilise uniquement les sources fournies. Si elles ne suffisent pas, choisis INDÉTERMINÉ.
"""

LANGUAGE_NAMES = {"fr": "français", "en": "anglais", "ar": "arabe"}


def parse_verdict(answer):
    if not answer:
        return "INDÉTERMINÉ"
    matches = VERDICT_RE.findall(answer)
    if not matches:
        return "INDÉTERMINÉ"
    v = re.sub(r"[\s-]+", " ", matches[-1].upper()).replace("INDETERMINE", "INDÉTERMINÉ")
    return v.replace("INDÉTERMINE", "INDÉTERMINÉ").replace("INDETERMINÉ", "INDÉTERMINÉ")


def default_laws_for_clause(clause):
    laws = detect_laws(clause)
    if laws:
        return laws
    laws = [TN, GDPR]
    if re.search(r"\b(ia|ai)\b|intelligence artificielle|artificial intelligence|algorithm|الذكاء الاصطناعي",
                 clause, re.IGNORECASE):
        laws.append(AI_ACT)
    return laws


class ClauseChecker:

    def __init__(self, pipeline, top_k=6):
        self.pipeline = pipeline
        self.top_k = top_k

    def check(self, clause, laws=None, languages=None, document_ids=None):
        if not isinstance(clause, str) or len(clause.strip()) < 10:
            raise ValueError("La clause doit contenir au moins 10 caractères.")
        if self.pipeline.generator is None:
            raise ValueError("Aucun générateur LLM configuré.")

        clause = clause.strip()
        laws = list(laws) if laws else default_laws_for_clause(clause)
        language = detect_question_language(clause)
        p = self.pipeline

        retrieval_results = p.retriever.multi_law_search(
            question=clause[:2000],
            laws=laws,
            top_k=self.top_k,
            document_ids=document_ids,
            languages=languages,
            languages_by_law=None if languages else LANGUAGES_BY_LAW[language],
            content_types=["article"],
            document_status_by_law=DOCUMENT_STATUS_BY_LAW,
        )
        context_data = p.context_builder.build_context(retrieval_results)
        sources = context_data["sources"]

        if not sources:
            result = p.response_formatter.format_response(
                question=clause, answer=None, sources=[], status="no_context")
            result.update({"verdict": "INDÉTERMINÉ", "laws_checked": laws, "mode": "clause_check"})
            return result

        prompt = CLAUSE_INSTRUCTIONS.format(
            laws=", ".join(laws), clause=clause,
            language_name=LANGUAGE_NAMES.get(language, "français"))
        answer = p.generator.generate(
            question=prompt, context=context_data["context"], sources=sources)

        validation = p.citation_validator.validate(answer=answer, sources=sources)
        ok = validation.get("is_valid", False) and not validation.get("unsupported_claims")
        result = p.response_formatter.format_response(
            question=clause, answer=answer, sources=sources,
            status="completed" if ok else "citation_warning",
            citation_validation=validation)
        result.update({
            "verdict": parse_verdict(answer),
            "laws_checked": laws,
            "laws_covered": sorted({s.get("law") for s in sources if s.get("law")}),
            "retrieval_count": len(retrieval_results),
            "mode": "clause_check",
        })
        return result
