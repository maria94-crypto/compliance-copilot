
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

EXTRACTED_DIR = PROJECT_ROOT / "data/processed/extracted"
CLEANED_DIR = PROJECT_ROOT / "data/processed/cleaned"

required_metadata = [
    "document_id",
    "country",
    "law",
    "language",
    "filename",
    "source",
    "publication_date",
    "status"
]

print("=" * 65)
print("VALIDATION DES DOCUMENTS NETTOYÉS")
print("=" * 65)

for cleaned_path in sorted(CLEANED_DIR.glob("*.json")):

    original_path = EXTRACTED_DIR / cleaned_path.name

    with open(original_path, encoding="utf-8") as f:
        original = json.load(f)

    with open(cleaned_path, encoding="utf-8") as f:
        cleaned = json.load(f)

    print(f"\nDOCUMENT : {cleaned_path.name}")

    # 1. Vérifier les métadonnées
    metadata_ok = all(
        cleaned.get(key) == original.get(key)
        for key in required_metadata
    )

    print("Métadonnées conservées :", metadata_ok)

    # 2. Vérifier le nombre de pages
    pages_ok = (
        len(original["pages"]) == len(cleaned["pages"])
    )

    print("Nombre de pages conservé :", pages_ok)

    # 3. Vérifier les numéros de pages
    page_numbers_ok = (
        [
            p["page_number"] for p in original["pages"]
        ]
        ==
        [
            p["page_number"] for p in cleaned["pages"]
        ]
    )

    print("Pagination conservée :", page_numbers_ok)

    # 4. Vérifier les pages vides
    empty_pages = [
        p["page_number"]
        for p in cleaned["pages"]
        if not p.get("text", "").strip()
    ]

    print("Pages vides :", empty_pages)

    # 5. Vérifier les méthodes d'extraction
    methods_ok = all(
        old["extraction_method"] == new["extraction_method"]
        for old, new in zip(
            original["pages"],
            cleaned["pages"]
        )
    )

    print("Méthodes d'extraction conservées :", methods_ok)

    # 6. Vérifier les compteurs de caractères
    counters_ok = all(
        page["character_count"] == len(page["text"])
        for page in cleaned["pages"]
    )

    print("Compteurs de caractères corrects :", counters_ok)

    # 7. Statut final
    all_ok = (
        metadata_ok
        and pages_ok
        and page_numbers_ok
        and not empty_pages
        and methods_ok
        and counters_ok
    )

    print("VALIDATION :", "OK" if all_ok else "À VÉRIFIER")

print("\n" + "=" * 65)
print("VALIDATION TERMINÉE")
print("=" * 65)
