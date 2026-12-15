"""Validation stricte des citations.

Enveloppe le CitationValidator existant et ajoute deux règles indépendantes
de la langue :
  1. une réponse sans aucune citation [Sx] n'est jamais valide ;
  2. une citation vers une source inexistante (ex. [S9] avec 5 sources) est invalide.

Motivation (évaluation du 15/12/2026) : au moins 4 réponses arabes sans
citation étaient marquées « completed ».
"""

import re

CITATION_RE = re.compile(r"\[S(\d+)\]", re.IGNORECASE)


def cited_source_numbers(answer):
    return {int(n) for n in CITATION_RE.findall(answer or "")}


def available_source_numbers(sources):
    numbers = set()
    for i, source in enumerate(sources or [], start=1):
        sid = str(source.get("source_id") or f"S{i}")
        match = re.fullmatch(r"S?(\d+)", sid.strip(), re.IGNORECASE)
        numbers.add(int(match.group(1)) if match else i)
    return numbers


class StrictCitationValidator:

    def __init__(self, base_validator):
        self.base = base_validator

    def validate(self, answer=None, sources=None, *args, **kwargs):
        result = dict(self.base.validate(answer=answer, sources=sources, *args, **kwargs) or {})

        cited = cited_source_numbers(answer)
        available = available_source_numbers(sources)
        unknown = sorted(cited - available)

        issues = list(result.get("strict_issues", []))
        if not cited:
            issues.append("no_citation")
        if unknown:
            issues.append("unknown_source_ids")

        result["cited_sources"] = sorted(f"S{n}" for n in cited)
        result["unknown_source_ids"] = [f"S{n}" for n in unknown]
        result["strict_issues"] = issues
        if issues:
            result["is_valid"] = False
        return result

    def __getattr__(self, name):
        # Les autres attributs/méthodes restent ceux du validateur d'origine.
        return getattr(self.base, name)
