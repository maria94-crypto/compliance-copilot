import json
import re
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
CLEANED_DIR = BASE_DIR / "data" / "processed" / "cleaned"

DOCUMENTS = [
    "EU_AI_ACT_FR",
    "EU_AI_ACT_EN",
    "EU_AI_ACT_FR_CURRENT",
    "EU_AI_ACT_EN_CURRENT",
]

ANNEX_PATTERN = re.compile(
    r"^\s*ANNEX(?:E)?\s+[IVXLCDM]+\s*$",
    re.IGNORECASE
)

for document_id in DOCUMENTS:
    path = CLEANED_DIR / f"{document_id}.json"

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    print("\n" + "=" * 70)
    print("DOCUMENT :", document_id)
    print("=" * 70)

    annexes = []

    for index, page in enumerate(data["pages"], start=1):
        page_number = page.get("page_number", index)

        for line in page["text"].splitlines():
            if ANNEX_PATTERN.match(line):
                annexes.append((page_number, line.strip()))

    if annexes:
        for page_number, heading in annexes:
            print(f"Page {page_number} : {heading}")

        print(f"\nNombre de titres d'annexes détectés : {len(annexes)}")
    else:
        print("AUCUNE ANNEXE DÉTECTÉE")