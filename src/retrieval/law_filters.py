
LAW_ALIASES = {
    "TN_2004_63": "Loi organique 2004-63",
    "Loi organique 2004-63": "Loi organique 2004-63",
    "GDPR": "GDPR",
    "EU_AI_ACT": "AI_ACT",
    "AI_ACT": "AI_ACT",
}

SUPPORTED_LAWS = {
    "TN_2004_63",
    "GDPR",
    "EU_AI_ACT",
}


def normalize_laws(laws):
    """
    Convertit les identifiants publics de l'API
    vers les valeurs exactes de metadata.law.
    """
    if laws is None:
        return None

    if not isinstance(laws, (list, tuple)):
        raise ValueError("laws doit être une liste d'identifiants.")

    normalized = []

    for law in laws:
        if not isinstance(law, str):
            raise ValueError("Chaque identifiant de loi doit être une chaîne.")

        law = law.strip()

        if law not in LAW_ALIASES:
            raise ValueError(
                f"Loi inconnue : {law}. "
                f"Valeurs acceptées : {', '.join(sorted(SUPPORTED_LAWS))}"
            )

        actual_law = LAW_ALIASES[law]

        if actual_law not in normalized:
            normalized.append(actual_law)

    return normalized
