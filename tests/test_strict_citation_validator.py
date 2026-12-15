from src.generation.strict_citation_validator import StrictCitationValidator


class LenientValidator:
    """Simule le validateur d'origine qui accepte tout (cas observé en arabe)."""

    def validate(self, answer, sources):
        return {"is_valid": True, "unsupported_claims": []}


SOURCES = [{"source_id": f"S{i}", "text": "..."} for i in range(1, 6)]


def test_answer_without_citation_is_invalid():
    v = StrictCitationValidator(LenientValidator()).validate(answer="مادة 6 تنص على ...", sources=SOURCES)
    assert v["is_valid"] is False
    assert "no_citation" in v["strict_issues"]


def test_unknown_source_id_is_invalid():
    v = StrictCitationValidator(LenientValidator()).validate(answer="Voir [S1] et [S9].", sources=SOURCES)
    assert v["is_valid"] is False
    assert v["unknown_source_ids"] == ["S9"]


def test_valid_answer_stays_valid():
    v = StrictCitationValidator(LenientValidator()).validate(answer="Le traitement est licite [S2].", sources=SOURCES)
    assert v["is_valid"] is True
    assert v["cited_sources"] == ["S2"]


def test_base_invalid_stays_invalid():
    class Strict:
        def validate(self, answer, sources):
            return {"is_valid": False, "unsupported_claims": ["x"]}
    v = StrictCitationValidator(Strict()).validate(answer="Texte [S1].", sources=SOURCES)
    assert v["is_valid"] is False


def test_positional_arguments_still_work():
    v = StrictCitationValidator(LenientValidator()).validate("Texte [S1].", SOURCES)
    assert v["is_valid"] is True
