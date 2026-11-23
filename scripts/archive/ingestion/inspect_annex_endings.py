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
    r"^\s*ANNEX(?:E)?\s+([IVXLCDM]+|\d+)\s*$",
    re.IGNORECASE
)

for document_id in DOCUMENTS:
    path = CLEANED_DIR / f"{document_id}.json"

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    pages = data["pages"]

    print("\n" + "=" * 75)
    print("DOCUMENT :", document_id)
    print("=" * 75)

    annexes = []

    for page_index, page in enumerate(pages):
        for line_index, line in enumerate(page["text"].splitlines()):
            match = ANNEX_PATTERN.match(line.strip())

            if match:
                annexes.append({
                    "number": match.group(1),
                    "page_index": page_index,
                    "line_index": line_index,
                    "page_number": page["page_number"],
                })

    # Afficher les deux dernières annexes et leur contexte
    for annex in annexes[-2:]:
        page = pages[annex["page_index"]]
        lines = page["text"].splitlines()

        print(
            f"\n--- ANNEXE {annex['number']} "
            f"(PAGE {annex['page_number']}) ---"
        )

        start = max(0, annex["line_index"] - 2)
        end = min(len(lines), annex["line_index"] + 12)

        print("\n".join(lines[start:end]))

    # Afficher la fin réelle du document
    last_page = pages[-1]
    last_lines = last_page["text"].splitlines()

    print(
        f"\n--- FIN DU DOCUMENT : PAGE "
        f"{last_page['page_number']} ---"
    )

    print("\n".join(last_lines[-25:]))