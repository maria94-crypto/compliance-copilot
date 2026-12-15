"""Routage des questions : langue, lois concernées, mode (simple / comparatif).

Module en Python pur (aucun modèle chargé) : facile à tester.
"""

import re

# Identifiants publics acceptés par src.retrieval.law_filters.normalize_laws
TN = "TN_2004_63"
GDPR = "GDPR"
AI_ACT = "EU_AI_ACT"
ALL_LAWS = [TN, GDPR, AI_ACT]

# Valeurs exactes de metadata.law (après normalize_laws)
TN_META = "Loi organique 2004-63"
GDPR_META = "GDPR"
AI_META = "AI_ACT"

# Mêmes choix que RAGPipeline.answer_comparative
DOCUMENT_STATUS_BY_LAW = {
    TN_META: "original",
    GDPR_META: "official_text",
    AI_META: "consolidated",
}

LANGUAGES_BY_LAW = {
    "fr": {TN_META: ["fr"], GDPR_META: ["fr"], AI_META: ["fr"]},
    "en": {TN_META: ["fr"], GDPR_META: ["en"], AI_META: ["en"]},
    # Pas de texte arabe dans le corpus : on cherche dans les versions françaises.
    "ar": {TN_META: ["fr"], GDPR_META: ["fr"], AI_META: ["fr"]},
}

LAW_PATTERNS = {
    TN: [
        r"tunisi", r"2004[-\s]?63", r"\binpdp\b", r"loi organique",
        r"تونس", r"التونسي", r"القانون الأساسي", r"2004-63",
    ],
    GDPR: [
        r"\brgpd\b", r"\bgdpr\b", r"règlement général", r"general data protection",
        r"règlement \(ue\) 2016/679", r"2016/679",
        r"اللائحة العامة لحماية البيانات", r"الأوروبي.*حماية البيانات",
    ],
    AI_ACT: [
        r"\bai act\b", r"\bia act\b", r"artificial intelligence act",
        r"règlement (européen )?sur l'(ia|intelligence artificielle)",
        r"2024/1689", r"système d'ia", r"systèmes d'ia", r"\bai system",
        r"intelligence artificielle", r"artificial intelligence",
        r"الذكاء الاصطناعي",
    ],
}

COMPARISON_PATTERNS = [
    r"compar", r"différen", r"differen", r"\bvs\.?\b", r"\bversus\b",
    r"\bentre\b.*\bet\b", r"\bbetween\b.*\band\b", r"similar", r"point(s)? commun",
    r"مقارنة", r"قارن", r"الفرق", r"الفروق", r"بين",
]

ARABIC_RE = re.compile(r"[؀-ۿ]")


def detect_question_language(question):
    """Utilise le détecteur du projet s'il existe, sinon une heuristique."""
    try:
        from src.utils.language_detector import detect_language
        lang = detect_language(question)
        if lang in LANGUAGES_BY_LAW:
            return lang
    except Exception:  # noqa: BLE001
        pass
    if ARABIC_RE.search(question):
        return "ar"
    english_markers = re.findall(
        r"\b(the|what|which|how|does|is|are|of|data|processing|must)\b",
        question.lower(),
    )
    return "en" if len(english_markers) >= 2 else "fr"


def detect_laws(question):
    q = question.lower()
    return [
        law for law in ALL_LAWS
        if any(re.search(p, q) for p in LAW_PATTERNS[law])
    ]


def is_comparison(question):
    q = question.lower()
    return any(re.search(p, q) for p in COMPARISON_PATTERNS)


def route_question(question, laws=None):
    """Décide du mode de traitement.

    - Lois fournies par l'utilisateur : elles sont respectées.
    - Sinon, les lois sont détectées dans la question.
    - Mode « comparative » si au moins 2 lois, ou si la question demande une
      comparaison (on compare alors loi tunisienne et RGPD par défaut).
    """
    language = detect_question_language(question)
    explicit = bool(laws)
    detected = list(laws) if explicit else detect_laws(question)
    wants_comparison = is_comparison(question)

    if len(detected) >= 2:
        mode = "comparative"
    elif wants_comparison and not explicit:
        mode = "comparative"
        extra = [TN, GDPR] if not detected else [TN if detected[0] != TN else GDPR]
        detected = detected + [law for law in extra if law not in detected]
    else:
        mode = "single"

    return {
        "language": language,
        "laws": detected or None,  # None = toutes les lois
        "mode": mode,
        "laws_source": "user" if explicit else ("detected" if detected else "all"),
    }
