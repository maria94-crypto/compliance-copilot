import pytest

from src.compliance.clause_checker import ClauseChecker, default_laws_for_clause, parse_verdict
from tests.fakes import FakePipeline


@pytest.mark.parametrize("text,expected", [
    ("... VERDICT: NON CONFORME", "NON CONFORME"),
    ("VERDICT : Partiellement conforme", "PARTIELLEMENT CONFORME"),
    ("**VERDICT:** CONFORME", "CONFORME"),
    ("VERDICT: indéterminé", "INDÉTERMINÉ"),
    ("pas de verdict", "INDÉTERMINÉ"),
])
def test_parse_verdict(text, expected):
    assert parse_verdict(text) == expected


def test_default_laws():
    assert default_laws_for_clause("Le client accepte le traitement de ses données.") == ["TN_2004_63", "GDPR"]
    assert "EU_AI_ACT" in default_laws_for_clause("Les candidatures sont triées par un système d'IA.")


def test_check_returns_verdict_and_sources():
    p = FakePipeline(answers=["Art. 27 [S1] ... VERDICT: NON CONFORME"])
    res = ClauseChecker(p).check("Le prestataire transfère les données sans information.")
    assert res["verdict"] == "NON CONFORME"
    assert res["status"] == "completed"
    assert res["mode"] == "clause_check"
    assert p.retriever.calls[0][0] == "multi_law_search"


def test_short_clause_rejected():
    with pytest.raises(ValueError):
        ClauseChecker(FakePipeline()).check("court")
