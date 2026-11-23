
import json
import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
INPUT_DIR = PROJECT_ROOT / "data" / "processed" / "cleaned"


def inspect_tunisian_article_105():
    path = INPUT_DIR / "TN_2004_63_FR.json"

    with open(path, "r", encoding="utf-8") as file:
        document = json.load(file)

    print("\n" + "=" * 80)
    print("LOI TUNISIENNE — RECHERCHE DE L'ARTICLE 105")
    print("=" * 80)

    pattern = re.compile(r"\b(?:Art\.?|Article)\s*105\b", re.IGNORECASE)

    for page in document["pages"]:
        lines = page["text"].splitlines()

        for index, line in enumerate(lines):
            if pattern.search(line.strip()):
                print(f"\nPage : {page['page_number']}")
                print("\n--- CONTEXTE AVANT ---")

                for context_line in lines[max(0, index - 3):index]:
                    print(context_line)

                print("\n--- CONTENU À PARTIR DE L'ARTICLE 105 ---")

                for context_line in lines[index:index + 45]:
                    print(context_line)

                print("\n--- FIN DU CONTEXTE ---")
                return

    print("Article 105 non trouvé.")


if __name__ == "__main__":
    inspect_tunisian_article_105()
