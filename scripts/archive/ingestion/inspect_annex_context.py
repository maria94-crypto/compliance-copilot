import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
CLEANED_DIR = BASE_DIR / "data" / "processed" / "cleaned"

DOCUMENTS = [
    "EU_AI_ACT_FR",
    "EU_AI_ACT_FR_CURRENT",
]

for document_id in DOCUMENTS:
    path = CLEANED_DIR / f"{document_id}.json"

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    print("\n" + "=" * 75)
    print("DOCUMENT :", document_id)
    print("=" * 75)

    pages = data["pages"]

    for i, page in enumerate(pages):
        lines = page["text"].splitlines()

        for j, line in enumerate(lines):
            if line.strip().upper() in ("ANNEXE I", "ANNEXE XIV"):
                print(f"\n--- PAGE {page['page_number']} ---")

                start = max(0, j - 3)
                end = min(len(lines), j + 15)

                for context_line in lines[start:end]:
                    print(context_line)

                next_page_index = i + 1

                if next_page_index < len(pages):
                    next_page = pages[next_page_index]
                    print(f"\n--- PAGE SUIVANTE : {next_page['page_number']} ---")
                    print("\n".join(next_page["text"].splitlines()[:10]))