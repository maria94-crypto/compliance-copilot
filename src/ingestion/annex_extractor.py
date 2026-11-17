import json
import re
from pathlib import Path


# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[2]

CLEANED_DIR = BASE_DIR / "data" / "processed" / "cleaned"
OUTPUT_DIR = BASE_DIR / "data" / "processed" / "annexes"

DOCUMENTS = [
    "EU_AI_ACT_FR",
    "EU_AI_ACT_EN",
    "EU_AI_ACT_FR_CURRENT",
    "EU_AI_ACT_EN_CURRENT",
]

EXPECTED_ANNEXES = {
    "EU_AI_ACT_FR": 13,
    "EU_AI_ACT_EN": 13,
    "EU_AI_ACT_FR_CURRENT": 14,
    "EU_AI_ACT_EN_CURRENT": 14,
}


# ============================================================
# REGEX PATTERNS
# ============================================================

ANNEX_HEADING_PATTERN = re.compile(
    r"^\s*ANNEX(?:E)?\s+([IVXLCDM]+|\d+)\s*$",
    re.IGNORECASE
)

# En-têtes répétés des versions consolidées
CURRENT_HEADER_PATTERN = re.compile(
    r"^\s*02024R1689\s*[—–-]\s*(?:FR|EN)\s*[—–-]"
    r"\s*\d{2}\.\d{2}\.\d{4}\s*[—–-].*$",
    re.IGNORECASE
)

# Pieds de page des versions originales et consolidées
FOOTER_PATTERNS = [
    re.compile(r"^\s*(?:FR|EN)\s*$", re.IGNORECASE),
    re.compile(r"^\s*\d+\s*/\s*\d+\s*$"),
]


# ============================================================
# HELPERS
# ============================================================

def get_annex_heading(line):
    """
    Retourne le numéro de l'annexe si la ligne est
    exactement un titre d'annexe.
    """
    match = ANNEX_HEADING_PATTERN.match(line.strip())

    if match:
        return match.group(1).upper()

    return None


def is_document_boilerplate(line):
    """
    Identifie les en-têtes et pieds de page techniques.
    Les marqueurs éditoriaux ▼B et ▼M1 sont conservés.
    """
    stripped = line.strip()

    if not stripped:
        return False

    if CURRENT_HEADER_PATTERN.match(stripped):
        return True

    return any(
        pattern.match(stripped)
        for pattern in FOOTER_PATTERNS
    )


def clean_annex_lines(lines):
    """
    Retire uniquement les éléments techniques de pagination.
    Ne modifie pas le contenu juridique.
    """
    return [
        line.rstrip()
        for line in lines
        if not is_document_boilerplate(line)
    ]


# ============================================================
# ANNEX DETECTION
# ============================================================

def find_annex_headings(document):
    """
    Détecte tous les titres d'annexes dans l'ordre du document.
    """
    headings = []

    for page_index, page in enumerate(document["pages"]):
        lines = page["text"].splitlines()

        for line_index, line in enumerate(lines):
            annex_number = get_annex_heading(line)

            if annex_number:
                headings.append({
                    "annex_number": annex_number,
                    "page_index": page_index,
                    "line_index": line_index,
                    "page_number": page["page_number"],
                })

    return headings


# ============================================================
# ANNEX EXTRACTION
# ============================================================

def extract_annexes(document, document_id):
    """
    Extrait chaque annexe jusqu'au titre de l'annexe suivante.
    La dernière annexe va jusqu'à la fin du document.
    """
    pages = document["pages"]
    headings = find_annex_headings(document)

    annexes = []

    for index, heading in enumerate(headings):

        start_page_index = heading["page_index"]
        start_line_index = heading["line_index"]

        if index + 1 < len(headings):
            next_heading = headings[index + 1]
            end_page_index = next_heading["page_index"]
            end_line_index = next_heading["line_index"]
        else:
            end_page_index = len(pages) - 1
            end_line_index = None

        annex_lines = []
        pages_with_content = []

        for page_index in range(start_page_index, end_page_index + 1):

            page = pages[page_index]
            lines = page["text"].splitlines()

            if page_index == start_page_index:
                first_line = start_line_index
            else:
                first_line = 0

            if page_index == end_page_index and end_line_index is not None:
                last_line = end_line_index
            else:
                last_line = len(lines)

            selected_lines = lines[first_line:last_line]
            cleaned_lines = clean_annex_lines(selected_lines)

            if any(line.strip() for line in cleaned_lines):
                pages_with_content.append(page["page_number"])

            annex_lines.extend(cleaned_lines)

        annex_text = "\n".join(annex_lines).strip()

        annex_number = heading["annex_number"]

        annexes.append({
            "annex_id": f"{document_id}_ANNEX_{annex_number}",
            "document_id": document_id,
            "annex_number": annex_number,
            "title": f"ANNEX {annex_number}",
            "start_page": (
                min(pages_with_content)
                if pages_with_content
                else heading["page_number"]
            ),
            "end_page": (
                max(pages_with_content)
                if pages_with_content
                else heading["page_number"]
            ),
            "text": annex_text,
            "character_count": len(annex_text),
        })

    return annexes


# ============================================================
# DOCUMENT PROCESSING
# ============================================================

def process_document(document_id):

    input_path = CLEANED_DIR / f"{document_id}.json"

    if not input_path.exists():
        print(f"FICHIER INTROUVABLE : {input_path}")
        return False

    with open(input_path, "r", encoding="utf-8") as file:
        document = json.load(file)

    annexes = extract_annexes(document, document_id)

    expected_count = EXPECTED_ANNEXES[document_id]
    actual_count = len(annexes)

    validation = {
        "expected_annex_count": expected_count,
        "actual_annex_count": actual_count,
        "annex_count_valid": actual_count == expected_count,
        "empty_annexes": [
            annex["annex_id"]
            for annex in annexes
            if not annex["text"].strip()
        ],
        "duplicate_annex_numbers": [],
    }

    numbers = [annex["annex_number"] for annex in annexes]

    validation["duplicate_annex_numbers"] = [
        number
        for number in set(numbers)
        if numbers.count(number) > 1
    ]

    validation["valid"] = (
        validation["annex_count_valid"]
        and not validation["empty_annexes"]
        and not validation["duplicate_annex_numbers"]
    )

    output = {
        "document_id": document_id,
        "annex_count": actual_count,
        "annexes": annexes,
        "validation": validation,
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    output_path = OUTPUT_DIR / f"{document_id}.json"

    with open(output_path, "w", encoding="utf-8") as file:
        json.dump(
            output,
            file,
            ensure_ascii=False,
            indent=4
        )

    print("\n" + "=" * 65)
    print("DOCUMENT :", document_id)
    print("=" * 65)

    for annex in annexes:
        print(
            f"Annexe {annex['annex_number']} : "
            f"pages {annex['start_page']}-{annex['end_page']} | "
            f"{annex['character_count']} caractères"
        )

    print("\nNombre attendu :", expected_count)
    print("Nombre extrait :", actual_count)
    print("Validation :", "OK" if validation["valid"] else "À VÉRIFIER")
    print("Fichier :", output_path)

    return validation["valid"]


# ============================================================
# MAIN
# ============================================================

def main():

    print("\nDÉBUT DE L'EXTRACTION DES ANNEXES")

    successful = 0

    for document_id in DOCUMENTS:
        if process_document(document_id):
            successful += 1

    print("\n" + "=" * 65)
    print("RÉSUMÉ")
    print("=" * 65)

    print("Documents traités :", len(DOCUMENTS))
    print("Documents validés :", successful)
    print("Documents à vérifier :", len(DOCUMENTS) - successful)

    if successful == len(DOCUMENTS):
        print("\nEXTRACTION TERMINÉE : VALIDATION INITIALE OK")
    else:
        print("\nATTENTION : CERTAINS DOCUMENTS NÉCESSITENT UNE VÉRIFICATION")


if __name__ == "__main__":
    main()
