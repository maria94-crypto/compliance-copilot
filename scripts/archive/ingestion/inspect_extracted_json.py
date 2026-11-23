
import json
from pathlib import Path

EXTRACTED_DIR = Path("data/processed/extracted")

for file_path in sorted(EXTRACTED_DIR.glob("*.json")):

    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    pages = data.get("pages", [])

    print("\n" + "=" * 70)
    print(f"DOCUMENT : {file_path.name}")
    print("=" * 70)

    print("Document ID :", data.get("document_id"))
    print("Language :", data.get("language"))
    print("Declared pages :", data.get("total_pages"))
    print("Extracted pages :", len(pages))
    print("OCR pages :", data.get("ocr_pages"))

    if not pages:
        print("WARNING: No pages found!")
        continue

    print("\nPage structure:")
    print(pages[0].keys())

    indexes = sorted(set([
        0,
        len(pages) // 2,
        len(pages) - 1
    ]))

    for index in indexes:
        page = pages[index]

        print(f"\n--- PAGE {index + 1} ---")

        # Adapt the field name after inspecting page structure
        print(json.dumps(
            page,
            ensure_ascii=False,
            indent=2
        )[:1200])
