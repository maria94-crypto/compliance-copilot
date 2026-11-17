import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
ARTICLES_DIR = BASE_DIR / "data" / "processed" / "articles"

DOCUMENTS = [
    "EU_AI_ACT_EN",
    "EU_AI_ACT_EN_CURRENT",
    "EU_AI_ACT_FR",
    "EU_AI_ACT_FR_CURRENT",
    "EU_GDPR_EN",
    "EU_GDPR_FR",
]

for document_id in DOCUMENTS:
    path = ARTICLES_DIR / f"{document_id}.json"

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    print("\n" + "=" * 60)
    print("DOCUMENT :", document_id)
    print("=" * 60)

    print("\n--- DOCUMENT CLOSING ---")

    closing = data.get("document_closing")

    if closing:
        print(closing)
    else:
        print("AUCUNE CLÔTURE DÉTECTÉE")

    if closing and (
        "ANNEX I" in closing
        or "ANNEXE I" in closing
    ):
        print("\nERREUR : UNE ANNEXE EST INCLUSE DANS LA CLÔTURE")