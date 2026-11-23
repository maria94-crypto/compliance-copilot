import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
ANNEX_DIR = BASE_DIR / "data" / "processed" / "annexes"

DOCUMENTS = [
    "EU_AI_ACT_FR",
    "EU_AI_ACT_EN",
    "EU_AI_ACT_FR_CURRENT",
    "EU_AI_ACT_EN_CURRENT",
]

for document_id in DOCUMENTS:

    path = ANNEX_DIR / f"{document_id}.json"

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    print("\n" + "=" * 75)
    print("DOCUMENT :", document_id)
    print("=" * 75)

    selected_numbers = (
        ["I", "XIII"]
        if not document_id.endswith("_CURRENT")
        else ["I", "XIII", "XIV"]
    )

    for number in selected_numbers:

        annex = next(
            (
                item for item in data["annexes"]
                if item["annex_number"] == number
            ),
            None
        )

        if annex is None:
            print(f"\nANNEXE {number} INTROUVABLE")
            continue

        lines = annex["text"].splitlines()

        print("\n" + "-" * 65)
        print(
            f"ANNEXE {number} | "
            f"Pages {annex['start_page']}-{annex['end_page']}"
        )
        print("-" * 65)

        print("\n--- DÉBUT ---")
        print("\n".join(lines[:12]))

        print("\n--- FIN ---")
        print("\n".join(lines[-12:]))

        print("\nNombre de lignes :", len(lines))
        print("Nombre de caractères :", annex["character_count"])