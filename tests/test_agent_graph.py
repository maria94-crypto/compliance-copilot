import pytest

pytest.importorskip("langgraph")

from src.agent.graph import ComplianceAgent  # noqa: E402
from tests.fakes import FakePipeline  # noqa: E402


def test_single_question_completes_first_try():
    p = FakePipeline(answers=["Le traitement est licite si... [S1]."])
    res = ComplianceAgent(p).run("Quelles sont les bases légales selon le RGPD ?")
    assert res["status"] == "completed"
    assert res["mode"] == "single"
    assert res["generation_attempts"] == 1
    assert p.retriever.calls[0][0] == "search"


def test_invalid_citations_trigger_one_regeneration():
    p = FakePipeline(answers=["Réponse sans citation.", "Réponse corrigée [S1]."])
    res = ComplianceAgent(p, max_retries=1).run("Bases légales selon le RGPD ?")
    assert res["generation_attempts"] == 2
    assert res["status"] == "completed"
    assert "RAPPEL IMPORTANT" in p.generator.prompts[1]


def test_retries_are_bounded():
    p = FakePipeline(answers=["Toujours invalide [S9]."])
    res = ComplianceAgent(p, max_retries=1).run("Bases légales selon le RGPD ?")
    assert res["generation_attempts"] == 2
    assert res["status"] == "citation_warning"


def test_comparative_uses_multi_law_search():
    p = FakePipeline(answers=["Tunisie [S2] ; UE [S1]."])
    res = ComplianceAgent(p).run("Compare la loi 2004-63 et le RGPD sur le consentement")
    assert res["mode"] == "comparative"
    name, _, kw = p.retriever.calls[0]
    assert name == "multi_law_search" and set(kw["laws"]) == {"TN_2004_63", "GDPR"}
    assert "INSTRUCTIONS DE COMPARAISON" in p.generator.prompts[0]


def test_no_context_skips_generation():
    p = FakePipeline(results=[])
    res = ComplianceAgent(p).run("Question sans résultat ?")
    assert res["status"] == "no_context"
    assert p.generator.prompts == []
