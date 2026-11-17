
import json
from pathlib import Path

FILE_PATH = Path(
    "data/processed/cleaned/EU_AI_ACT_EN_CURRENT.json"
)

TARGETS = {
    92: ["Article 75"],
    101: ["Article 77"],
    119: ["Article 92"],
    138: ["Article 17"],
    151: ["Article 29"],
}


def main():

    with open(FILE_PATH, "r", encoding="utf-8") as file:
        document = json.load(file)

    for page in document["pages"]:

        page_number = page["page_number"]

        if page_number not in TARGETS:
            continue

        lines = page["text"].splitlines()

        print("\n" + "=" * 70)
        print(f"PAGE {page_number}")
        print("=" * 70)

        for index, line in enumerate(lines):

            if any(
                target.lower() in line.lower()
                for target in TARGETS[page_number]
            ):

                start = max(0, index - 3)
                end = min(len(lines), index + 6)

                for i in range(start, end):
                    prefix = ">> " if i == index else "   "
                    print(prefix + lines[i].strip())

                print("-" * 50)


if __name__ == "__main__":
    main()
