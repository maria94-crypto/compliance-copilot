
import json
from pathlib import Path

INPUT_DIR = Path("data/processed/cleaned")

SUSPICIOUS = {
    "EU_AI_ACT_EN": {
        70, 99, 118, 133, 136
    },
    "EU_GDPR_EN": {
        71
    },
    "EU_AI_ACT_EN_CURRENT": {
        8, 43, 45, 86, 98, 110, 116, 119, 138, 151
    }
}


def inspect_context(file_path):

    with open(file_path, "r", encoding="utf-8") as file:
        document = json.load(file)

    document_id = document.get("document_id")

    if document_id not in SUSPICIOUS:
        return

    print("\n" + "=" * 70)
    print(f"DOCUMENT : {document_id}")
    print("=" * 70)

    for page in document.get("pages", []):

        page_number = page.get("page_number")

        if page_number not in SUSPICIOUS[document_id]:
            continue

        lines = page.get("text", "").splitlines()

        print(f"\n--- PAGE {page_number} ---")

        for index, line in enumerate(lines):

            if "Article" in line:

                start = max(0, index - 2)
                end = min(len(lines), index + 3)

                for i in range(start, end):
                    prefix = ">> " if i == index else "   "
                    print(prefix + lines[i].strip())

                print("-" * 40)


def main():

    for file_path in sorted(INPUT_DIR.glob("*.json")):
        inspect_context(file_path)


if __name__ == "__main__":
    main()
