import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]

EXTRACTED_DIR = BASE_DIR / "data" / "processed" / "extracted"
CLEANED_DIR = BASE_DIR / "data" / "processed" / "cleaned"

CHECKS = {
    "EU_AI_ACT_FR_CURRENT": {
        128: ["ANNEXE I", "Section A"],
    },
    "EU_AI_ACT_EN_CURRENT": {
        128: ["ANNEX I", "Section A"],
        150: ["ANNEX XIV", "Conformity assessment"],
    },
}

for document_id, pages_to_check in CHECKS.items():

    print("\n" + "=" * 75)
    print("DOCUMENT :", document_id)
    print("=" * 75)

    for page_number, keywords in pages_to_check.items():

        print(f"\n{'-' * 65}")
        print("PAGE :", page_number)
        print("-" * 65)

        for folder_name, folder in [
            ("EXTRACTED", EXTRACTED_DIR),
            ("CLEANED", CLEANED_DIR),
        ]:

            path = folder / f"{document_id}.json"

            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)

            page = next(
                (
                    p for p in data["pages"]
                    if p["page_number"] == page_number
                ),
                None
            )

            print(f"\n--- {folder_name} ---")

            if page is None:
                print("PAGE INTROUVABLE")
                continue

            lines = page["text"].splitlines()

            for i, line in enumerate(lines):
                if any(word.lower() in line.lower() for word in keywords):
                    start = max(0, i - 2)
                    end = min(len(lines), i + 10)

                    print("\n".join(lines[start:end]))
                    print()