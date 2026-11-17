
import json
import re
import unicodedata
from pathlib import Path
from collections import Counter

# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[2]

MANIFEST_PATH = BASE_DIR / "data" / "document_manifest.json"
CLEANED_DIR = BASE_DIR / "data" / "processed" / "cleaned"

# Exemples de mots fusionnés déjà repérés dans le corpus.
KNOWN_FUSED_WORDS = {
    "spécifiqued'entrées",
    "étémis",
    "unionaviation",
    "council,and",
    "pursuantto",
    "inaccordance",
    "themodel",
}

MAX_EXAMPLES = 30

# ============================================================
# MOTIFS DE DÉTECTION
# ============================================================

WORD_PATTERN = re.compile(
    r"[A-Za-zÀ-ÖØ-öø-ÿ]+(?:['’][A-Za-zÀ-ÖØ-öø-ÿ]+)*"
)

CAMEL_CASE_PATTERN = re.compile(
    r"[a-zà-öø-ÿ][A-ZÀ-ÖØ-Þ]"
)

LONG_WORD_LENGTH = 30

# ============================================================
# FONCTIONS
# ============================================================

def load_json(path):
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def detect_control_characters(text):
    suspicious = []

    for position, char in enumerate(text):
        if unicodedata.category(char) == "Cc":
            if char not in "\n\r\t":
                suspicious.append(
                    (position, f"U+{ord(char):04X}")
                )

    return suspicious


def audit_text(text):
    findings = {
        "known_fused": [],
        "camel_case": [],
        "long_words": [],
        "control_chars": [],
        "replacement_chars": [],
    }

    if not isinstance(text, str):
        return findings

    # 1. Mots fusionnés déjà connus
    for match in WORD_PATTERN.finditer(text):
        token = match.group()
        if token.casefold() in KNOWN_FUSED_WORDS:
            findings["known_fused"].append(token)

    # 2. Enchaînements suspects majuscule/minuscule
    findings["camel_case"] = CAMEL_CASE_PATTERN.findall(text)

    # 3. Mots anormalement longs
    for match in WORD_PATTERN.finditer(text):
        token = match.group()
        if len(token) >= LONG_WORD_LENGTH:
            findings["long_words"].append(token)

    # 4. Caractères de contrôle
    findings["control_chars"] = detect_control_characters(text)

    # 5. Caractère de remplacement Unicode
    findings["replacement_chars"] = text.count("\uFFFD")

    return findings


def print_examples(title, examples):
    if not examples:
        return

    print(f"\n  {title} : {len(examples)} occurrence(s)")

    for example in examples[:MAX_EXAMPLES]:
        print(f"    - {example}")

    if len(examples) > MAX_EXAMPLES:
        print(
            f"    ... {len(examples) - MAX_EXAMPLES} "
            "autres occurrences non affichées."
        )


# ============================================================
# AUDIT PRINCIPAL
# ============================================================

def main():

    print("=" * 70)
    print("AUDIT DE QUALITÉ TEXTUELLE DU CORPUS")
    print("=" * 70)

    manifest = load_json(MANIFEST_PATH)

    total_pages = 0
    total_chars = 0
    total_findings = Counter()

    for document in manifest:

        document_id = document["document_id"]
        path = CLEANED_DIR / f"{document_id}.json"

        print("\n" + "=" * 70)
        print(f"DOCUMENT : {document_id}")
        print("=" * 70)

        if not path.exists():
            print("[ERREUR] Fichier nettoyé introuvable.")
            continue

        data = load_json(path)
        pages = data.get("pages", [])

        document_findings = Counter()

        for page in pages:

            if not isinstance(page, dict):
                continue

            page_number = page.get("page_number")
            text = page.get("text", "")

            total_pages += 1
            total_chars += len(text)

            findings = audit_text(text)

            for category, values in findings.items():

                if not values:
                    continue

                if isinstance(values, int):
                    count = values
                    examples = []
                else:
                    count = len(values)
                    examples = values

                document_findings[category] += count
                total_findings[category] += count

                print(f"\nPage {page_number} :")

                if category == "known_fused":
                    print_examples(
                        "MOTS FUSIONNÉS CONNUS",
                        examples
                    )

                elif category == "camel_case":
                    print_examples(
                        "TRANSITIONS MAJUSCULE/MINUSCULE",
                        examples
                    )

                elif category == "long_words":
                    print_examples(
                        "MOTS TRÈS LONGS À EXAMINER",
                        examples
                    )

                elif category == "control_chars":
                    print_examples(
                        "CARACTÈRES DE CONTRÔLE",
                        examples
                    )

                elif category == "replacement_chars":
                    print(
                        f"  CARACTÈRES DE REMPLACEMENT : {count}"
                    )

        print("\nBILAN DU DOCUMENT :")

        for category, count in document_findings.items():
            print(f"  {category} : {count}")

        if not document_findings:
            print("  Aucune anomalie détectée par ces règles.")

    # ========================================================
    # RAPPORT FINAL
    # ========================================================

    print("\n" + "=" * 70)
    print("RAPPORT GLOBAL")
    print("=" * 70)

    print(f"Nombre de pages analysées : {total_pages}")
    print(f"Nombre de caractères analysés : {total_chars}")

    for category, count in total_findings.items():
        print(f"{category} : {count}")

    if not total_findings:
        print("Aucune anomalie détectée par les règles configurées.")

    print("\nAudit terminé.")
    print("Aucun fichier source n'a été modifié.")
    print("=" * 70)


if __name__ == "__main__":
    main()
