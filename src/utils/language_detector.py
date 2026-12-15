
import re


def detect_language(text: str) -> str:
    """
    Détecte la langue principale d'un texte.
    Langues supportées : français (fr), anglais (en), arabe (ar).
    """

    if not isinstance(text, str) or not text.strip():
        return "fr"

    # Détection de l'arabe à partir de son alphabet
    arabic_chars = re.findall(r"[\u0600-\u06FF]", text)

    if len(arabic_chars) >= 2:
        return "ar"

    # Normalisation pour la détection lexicale
    words = set(re.findall(r"\b[a-zA-ZÀ-ÿ]+\b", text.lower()))

    french_words = {
        "le", "la", "les", "des", "une", "un", "et",
        "est", "sont", "pour", "dans", "avec", "quelles",
        "quelle", "comment", "doit", "doivent", "données",
        "personnelles", "traitement", "sécurité"
    }

    english_words = {
        "the", "a", "an", "and", "is", "are", "for",
        "with", "what", "which", "how", "does", "do",
        "should", "data", "personal", "processing",
        "security", "requirements"
    }

    fr_score = len(words & french_words)
    en_score = len(words & english_words)

    if fr_score > en_score:
        return "fr"

    if en_score > fr_score:
        return "en"

    # Français par défaut en cas d'ambiguïté
    return "fr"
