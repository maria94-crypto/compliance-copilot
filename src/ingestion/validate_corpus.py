
from importlib import metadata
import json
from pathlib import Path
from collections import Counter

# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[2]

MANIFEST_PATH = BASE_DIR / "data" / "document_manifest.json"
EXTRACTED_DIR = BASE_DIR / "data" / "processed" / "extracted"
CLEANED_DIR = BASE_DIR / "data" / "processed" / "cleaned"
ARTICLES_DIR = BASE_DIR / "data" / "processed" / "articles"
ANNEXES_DIR = BASE_DIR / "data" / "processed" / "annexes"

EXPECTED_ARTICLES = {
    "TN_2004_63_FR": 105,
    "EU_GDPR_FR": 99,
    "EU_GDPR_EN": 99,
    "EU_AI_ACT_FR": 113,
    "EU_AI_ACT_EN": 113,
    "EU_AI_ACT_FR_CURRENT": 119,
    "EU_AI_ACT_EN_CURRENT": 119,
}

EXPECTED_ANNEXES = {
    "EU_AI_ACT_FR": 13,
    "EU_AI_ACT_EN": 13,
    "EU_AI_ACT_FR_CURRENT": 14,
    "EU_AI_ACT_EN_CURRENT": 14,
}


# ============================================================
# UTILITAIRES
# ============================================================

errors = []
warnings = []


def load_json(path):
    """Charge un fichier JSON et signale les erreurs."""
    if not path.exists():
        errors.append(f"Fichier introuvable : {path}")
        return None

    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as exc:
        errors.append(f"JSON invalide : {path} | {exc}")
    except OSError as exc:
        errors.append(f"Erreur de lecture : {path} | {exc}")

    return None


def check_non_empty(value):
    return isinstance(value, str) and bool(value.strip())


def check_unique(values):
    counts = Counter(values)
    return [value for value, count in counts.items() if count > 1]
def validate_metadata_consistency(metadata, manifest_doc, label):
    """Compare les métadonnées avec le manifest."""

    fields = [
        "document_id",
        "country",
        "law",
        "language",
        "filename",
        "source",
        "publication_date",
        "consolidated_date",
        "status",
    ]

    for field in fields:
        actual = metadata.get(field)
        expected = manifest_doc.get(field)

        if actual != expected:
            errors.append(
                f"{label} : métadonnée '{field}' incohérente. "
                f"Attendu : {expected} | Trouvé : {actual}"
            )


# ============================================================
# 1. VALIDATION DU MANIFEST
# ============================================================

def validate_manifest():
    print("\n[1] VALIDATION DU MANIFEST")

    manifest = load_json(MANIFEST_PATH)

    if manifest is None:
        return []

    if not isinstance(manifest, list):
        errors.append("Le manifest doit contenir une liste de documents.")
        return []

    document_ids = [
        doc.get("document_id")
        for doc in manifest
        if isinstance(doc, dict)
    ]

    duplicates = check_unique(document_ids)

    if duplicates:
        errors.append(f"Identifiants dupliqués dans le manifest : {duplicates}")

    required_fields = [
        "document_id",
        "country",
        "law",
        "language",
        "filename",
        "source",
        "publication_date",
        "consolidated_date",
        "status",
    ]

    for index, doc in enumerate(manifest):
        if not isinstance(doc, dict):
            errors.append(f"Entrée {index} du manifest invalide.")
            continue

        for field in required_fields:
            if not check_non_empty(doc.get(field)):
                errors.append(
                    f"Champ '{field}' absent ou vide dans l'entrée {index}."
                )

    print(f"Documents déclarés : {len(manifest)}")
    print("Validation du manifest terminée.")

    if len(manifest) != 7:
        errors.append(
            f"Nombre de documents inattendu : {len(manifest)} au lieu de 7."
        )

    return manifest


# ============================================================
# 2. VALIDATION DES FICHIERS EXTRAITS ET NETTOYÉS
# ============================================================

def validate_processed_documents(manifest):
    print("\n[2] VALIDATION DES DOCUMENTS EXTRAITS ET NETTOYÉS")

    for doc in manifest:
        document_id = doc["document_id"]

        for folder, label in [
            (EXTRACTED_DIR, "EXTRACTED"),
            (CLEANED_DIR, "CLEANED"),
        ]:
            path = folder / f"{document_id}.json"
            data = load_json(path)

            if data is None:
                continue

            if data.get("document_id") != document_id:
              errors.append(
               f"{label} : document_id incohérent pour {document_id}."
           )

            pages = data.get("pages")

            if not isinstance(pages, list) or not pages:
                errors.append(
                    f"{label} : aucune page valide pour {document_id}."
                )
                continue

            page_numbers = [
                page.get("page_number")
                for page in pages
                if isinstance(page, dict)
            ]

            duplicates = check_unique(page_numbers)

            if duplicates:
                errors.append(
                    f"{label} : pages dupliquées dans {document_id} : {duplicates}"
                )

            empty_pages = [
                page.get("page_number")
                for page in pages
                if isinstance(page, dict)
                and not check_non_empty(page.get("text"))
            ]

            if empty_pages:
                warnings.append(
                    f"{label} : pages vides dans {document_id} : {empty_pages}"
                )

            metadata = data

            if metadata.get("language") != doc.get("language"):
                errors.append(
                    f"{label} : langue incohérente pour {document_id}."
                )

            if metadata.get("publication_date") != doc.get("publication_date"):
                errors.append(
                    f"{label} : date de publication incohérente pour {document_id}."
                )

            if metadata.get("extraction_status") != "completed":
                warnings.append(
                    f"{label} : extraction_status différent de completed "
                    f"pour {document_id}."
                )

    print("Contrôle des fichiers extraits et nettoyés terminé.")


# ============================================================
# 3. VALIDATION DES ARTICLES
# ============================================================


def validate_articles(manifest):
    print("\n[3] VALIDATION DES ARTICLES")

    for doc in manifest:
        document_id = doc["document_id"]
        path = ARTICLES_DIR / f"{document_id}.json"

        data = load_json(path)

        if data is None:
            continue

        metadata = data.get("document_metadata", {})
        articles = data.get("articles", [])

        # Vérification des métadonnées
        if not isinstance(metadata, dict):
            errors.append(
                f"Articles : document_metadata invalide pour {document_id}."
            )
        else:
            validate_metadata_consistency(
                metadata,
                doc,
                f"Articles ({document_id})"
            )

        # Vérification de la structure des articles
        if not isinstance(articles, list):
            errors.append(
                f"Articles : structure invalide pour {document_id}."
            )
            continue

        expected = EXPECTED_ARTICLES.get(document_id)

        if expected is not None and len(articles) != expected:
            errors.append(
                f"{document_id} : {len(articles)} articles au lieu de {expected}."
            )

        if data.get("article_count") != len(articles):
            errors.append(
                f"{document_id} : article_count ne correspond pas au nombre réel."
            )

        article_ids = [
            a.get("article_id") for a in articles if isinstance(a, dict)
        ]
        article_numbers = [
            a.get("article_number_normalized")
            for a in articles if isinstance(a, dict)
        ]

        duplicate_ids = check_unique(article_ids)
        duplicate_numbers = check_unique(article_numbers)

        if duplicate_ids:
            errors.append(
                f"{document_id} : identifiants d'articles dupliqués : {duplicate_ids}"
            )

        if duplicate_numbers:
            errors.append(
                f"{document_id} : numéros d'articles dupliqués : {duplicate_numbers}"
            )

        for article in articles:
            if not isinstance(article, dict):
                errors.append(
                    f"{document_id} : élément article invalide."
                )
                continue

            if not check_non_empty(article.get("text")):
                errors.append(
                    f"{document_id} : article vide : {article.get('article_number')}"
                )

        if not check_non_empty(data.get("document_closing")):
            warnings.append(
                f"{document_id} : clôture officielle absente ou vide."
            )

        validation = data.get("validation", {})

        if not isinstance(validation, dict) or validation.get("status") != "passed":
            warnings.append(
                f"{document_id} : validation interne des articles non passée."
            )

        print(
            f"{document_id} : {len(articles)} articles "
            f"(attendu : {expected})"
        )

    print("Contrôle des articles terminé.")

# ============================================================
# 4. VALIDATION DES ANNEXES
# ============================================================

def validate_annexes(manifest):
    print("\n[4] VALIDATION DES ANNEXES")

    for document_id, expected in EXPECTED_ANNEXES.items():

        path = ANNEXES_DIR / f"{document_id}.json"
        data = load_json(path)

        if data is None:
            continue

        if data.get("document_id") != document_id:
         errors.append(
         f"Annexes : document_id incohérent pour {document_id}."
     )

        annexes = data.get("annexes", [])

        if not isinstance(annexes, list):
            errors.append(
                f"Annexes : structure invalide pour {document_id}."
            )
            continue

        if len(annexes) != expected:
            errors.append(
                f"{document_id} : {len(annexes)} annexes au lieu de {expected}."
            )

        if data.get("annex_count") != len(annexes):
            errors.append(
                f"{document_id} : annex_count ne correspond pas au nombre réel."
            )

        annex_ids = [a.get("annex_id") for a in annexes]
        annex_numbers = [a.get("annex_number") for a in annexes]

        duplicate_ids = check_unique(annex_ids)
        duplicate_numbers = check_unique(annex_numbers)

        if duplicate_ids:
            errors.append(
                f"{document_id} : identifiants d'annexes dupliqués : {duplicate_ids}"
            )

        if duplicate_numbers:
            errors.append(
                f"{document_id} : numéros d'annexes dupliqués : {duplicate_numbers}"
            )

        for annex in annexes:
            if not check_non_empty(annex.get("text")):
                errors.append(
                    f"{document_id} : annexe vide : {annex.get('annex_number')}"
                )

            if annex.get("document_id") != document_id:
                errors.append(
                    f"{document_id} : document_id incorrect dans une annexe."
                )

        validation = data.get("validation", {})

        if validation.get("valid") is not True:
            warnings.append(
                f"{document_id} : validation interne des annexes non passée."
            )

        print(
            f"{document_id} : {len(annexes)} annexes "
            f"(attendu : {expected})"
        )

    print("Contrôle des annexes terminé.")


# ============================================================
# 5. RAPPORT FINAL
# ============================================================

def main():
    print("=" * 65)
    print("VALIDATION GLOBALE DU CORPUS JURIDIQUE")
    print("=" * 65)

    manifest = validate_manifest()

    if not manifest:
        print("\nImpossible de continuer sans manifest valide.")
        return

    validate_processed_documents(manifest)
    validate_articles(manifest)
    validate_annexes(manifest)

    print("\n" + "=" * 65)
    print("RAPPORT FINAL")
    print("=" * 65)

    print(f"\nErreurs : {len(errors)}")
    for error in errors:
        print("[ERREUR]", error)

    print(f"\nAvertissements : {len(warnings)}")
    for warning in warnings:
        print("[AVERTISSEMENT]", warning)

    if errors:
        print("\nSTATUT GLOBAL : ÉCHEC")
    else:
        print("\nSTATUT GLOBAL : VALIDATION STRUCTURELLE RÉUSSIE")

    print("=" * 65)


if __name__ == "__main__":
    main()
