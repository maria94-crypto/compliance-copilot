from src.agent.routing import detect_laws, route_question


def test_detects_single_law_fr():
    r = route_question("Quelles sont les bases légales du traitement selon le RGPD ?")
    assert r["mode"] == "single" and r["laws"] == ["GDPR"]


def test_two_laws_is_comparative():
    r = route_question("Différences entre la loi 2004-63 et le RGPD sur le consentement")
    assert r["mode"] == "comparative"
    assert set(r["laws"]) == {"TN_2004_63", "GDPR"}


def test_comparison_without_law_defaults_to_tn_and_gdpr():
    r = route_question("Compare les règles sur le consentement")
    assert r["mode"] == "comparative" and set(r["laws"]) == {"TN_2004_63", "GDPR"}


def test_user_laws_are_respected():
    r = route_question("Compare les règles sur le consentement", laws=["GDPR"])
    assert r["mode"] == "single" and r["laws"] == ["GDPR"] and r["laws_source"] == "user"


def test_no_law_means_all_laws():
    r = route_question("Qu'est-ce qu'une donnée à caractère personnel ?")
    assert r["laws"] is None and r["mode"] == "single"


def test_arabic_question():
    r = route_question("ما هي شروط معالجة المعطيات الشخصية في القانون التونسي؟")
    assert r["language"] == "ar" and "TN_2004_63" in r["laws"]


def test_english_ai_act():
    assert detect_laws("What are the obligations for high-risk AI systems under the AI Act?") == ["EU_AI_ACT"]
