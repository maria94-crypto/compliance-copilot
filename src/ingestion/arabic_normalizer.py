
import re
import unicodedata


# ==========================================
# ARABIC NORMALIZATION
# ==========================================

def normalize_arabic(text):
    """
    Normalisation destinée à faciliter la recherche
    dans les textes arabes.

    Le texte original n'est jamais modifié.
    """

    if not isinstance(text, str):
        return ""

    # Normalisation Unicode
    text = unicodedata.normalize("NFC", text)

    # Supprimer les diacritiques arabes
    text = re.sub(
        r"[\u064B-\u065F\u0670]",
        "",
        text
    )

    # Normaliser les variantes de l'alif
    text = re.sub(
        r"[أإآٱ]",
        "ا",
        text
    )

    # Normaliser alif maqsura
    text = text.replace("ى", "ي")

    # Normaliser ta marbuta
    # À utiliser uniquement pour la recherche approximative
    text = text.replace("ة", "ه")

    # Normaliser tatweel
    text = text.replace("ـ", "")

    # Réduire les espaces multiples
    text = re.sub(r"\s+", " ", text)

    return text.strip()


# ==========================================
# TESTS
# ==========================================

if __name__ == "__main__":

    examples = [
        "أَحكام حماية البيانات",
        "إدارة البيانات الشخصية",
        "القانون المتعلق بحماية المعطيات الشخصية",
        "الذكاء الاصطناعي"
    ]

    print("=" * 60)
    print("ARABIC NORMALIZATION - COMPLIANCE COPILOT")
    print("=" * 60)

    for original in examples:

        normalized = normalize_arabic(original)

        print("\nOriginal :", original)
        print("Normalized :", normalized)

