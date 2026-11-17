
import json
import re
from pathlib import Path
from collections import Counter


# ============================================================
# CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_DIR = PROJECT_ROOT / "data" / "processed" / "cleaned"
OUTPUT_DIR = PROJECT_ROOT / "data" / "processed" / "articles"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# Nombre d'articles attendus après validation manuelle
EXPECTED_ARTICLES = {
    "TN_2004_63_FR": 105,
    "EU_GDPR_FR": 99,
    "EU_GDPR_EN": 99,
    "EU_AI_ACT_FR": 113,
    "EU_AI_ACT_EN": 113,
    "EU_AI_ACT_FR_CURRENT": 119,
    "EU_AI_ACT_EN_CURRENT": 119,
}


# Marqueurs éditoriaux des textes consolidés EUR-Lex
EDITORIAL_MARKER = re.compile(
    r"^\s*▼[A-Z0-9]+\s*$"
)


# ============================================================
# REGEX DES TITRES
# ============================================================


EU_ARTICLE_PATTERN = re.compile(
    r"^\s*Article\s+"
    r"(premier|\d+(?:\s*(?:bis|ter|quater|quinquies)|[a-z])?)"
    r"\s*\.?\s*$",
    re.IGNORECASE
)

TN_ARTICLE_PATTERN = re.compile(
    r"^\s*(?:Art\.?\s*(\d+(?:\s*(?:bis|ter)|[a-z])?)"
    r"|Article\s+(premier|\d+))"
    r"\s*\.?\s*(.*)$",
    re.IGNORECASE
)



# Les références qui sont suivies d'une phrase complète
# ne doivent pas être considérées comme des titres.
SENTENCE_ENDING = re.compile(r"[.!?;:]$")

NUMBERED_PARAGRAPH = re.compile(
    r"^\s*(?:\d+\.?|[a-z]\)|\([a-z0-9]+\))\s*$",
    re.IGNORECASE
)


# ============================================================
# OUTILS
# ============================================================

def normalize_article_number(number):
    """Normalise uniquement l'identifiant, jamais le texte juridique."""

    number = number.strip().lower()
    number = re.sub(r"\s+", "_", number)

    replacements = {
        "premier": "1",
        "1er": "1",
        "bis": "bis",
        "ter": "ter",
        "quater": "quater",
        "quinquies": "quinquies",
    }

    return replacements.get(number, number)


def get_article_match(line, is_tunisian):
    pattern = TN_ARTICLE_PATTERN if is_tunisian else EU_ARTICLE_PATTERN

    match = pattern.match(line)

    if not match:
        return None

    if is_tunisian:
        number = match.group(1) or match.group(2)
        title_remainder = match.group(3) or ""
    else:
        number = match.group(1)
        title_remainder = ""

    return {
        "number": normalize_article_number(number),
        "original_number": number.strip(),
        "remainder": title_remainder.strip()
    }

def get_next_content_line(lines, index):
    """
    Retourne la première ligne significative après un candidat.
    Ignore les lignes vides et les marqueurs éditoriaux.
    """

    for next_index in range(index + 1, len(lines)):

        candidate = lines[next_index].strip()

        if not candidate:
            continue

        if EDITORIAL_MARKER.match(candidate):
            continue

        return candidate

    return ""
def get_previous_content_line(lines, index):
    for previous_index in range(index - 1, -1, -1):
        candidate = lines[previous_index].strip()

        if not candidate:
            continue

        if EDITORIAL_MARKER.match(candidate):
            continue

        return candidate

    return ""


# ============================================================
# DÉTECTION DES FRONTIÈRES ET DES PIEDS DE PAGE
# ============================================================

CHAPTER_HEADING_PATTERN = re.compile(
    r"^\s*(?:CHAPITRE|CHAPTER)\s+[IVXLCDM]+\s*$",
    re.IGNORECASE
)


# ---------------------------------------------------------
# DOCUMENT HEADERS / FOOTERS
# ---------------------------------------------------------

GDPR_FOOTER_PATTERNS = [
    re.compile(r"^\s*\d{1,2}\.\d{1,2}\.\d{4}\s*$"),
    re.compile(r"^\s*L\s+\d+/\d+\s*$", re.IGNORECASE),
    re.compile(
        r"^\s*Journal officiel de l'Union européenne\s*$",
        re.IGNORECASE
    ),
    re.compile(
        r"^\s*Official Journal of the European Union\s*$",
        re.IGNORECASE
    ),
    re.compile(r"^\s*(?:FR|EN)\s*$"),
]

AI_ACT_FOOTER_PATTERNS = [
    re.compile(
        r"^\s*(?:JO L du|OJ L,)\s+\d{1,2}\.\d{1,2}\.\d{4}\s*$",
        re.IGNORECASE
    ),
    re.compile(
        r"^\s*ELI:\s*https?://\S+\s*$",
        re.IGNORECASE
    ),
    re.compile(r"^\s*\d{1,3}/\d{1,3}\s*$"),
    re.compile(
        r"^\s*02024R1689\s*[—–-]\s*(?:FR|EN)\s*[—–-].*$",
        re.IGNORECASE
    ),
    re.compile(r"^\s*(?:FR|EN)\s*$"),
]


def is_chapter_heading(line):
    return bool(CHAPTER_HEADING_PATTERN.match(line.strip()))


def is_document_footer_line(document_id, line):
    line = line.strip()

    if document_id in ("EU_GDPR_FR", "EU_GDPR_EN"):
        return any(
            pattern.match(line)
            for pattern in GDPR_FOOTER_PATTERNS
        )

    if document_id.startswith("EU_AI_ACT"):
        return any(
            pattern.match(line)
            for pattern in AI_ACT_FOOTER_PATTERNS
        )

    return False


# ---------------------------------------------------------
# DOCUMENT CLOSING
# ---------------------------------------------------------

def is_tunisian_closing_start(line):
    return bool(re.match(
        r"^\s*La présente loi organique sera publiée au Journal",
        line,
        re.IGNORECASE
    ))


def is_eu_document_closing_start(document_id, line):
    if not document_id.startswith(("EU_GDPR", "EU_AI_ACT")):
        return False

    french_formula = re.match(
        r"^\s*Le présent règlement est obligatoire dans tous ses éléments",
        line,
        re.IGNORECASE
    )

    english_formula = re.match(
        r"^\s*This Regulation shall be binding in its entirety",
        line,
        re.IGNORECASE
    )

    return bool(french_formula or english_formula)

def is_ai_act_annex_heading(document_id, line):
    if not document_id.startswith("EU_AI_ACT"):
        return False

    return bool(re.match(
        r"^\s*ANNEX(?:E)?\s+(?:[IVXLCDM]+|\d+)\s*$",
        line.strip(),
        re.IGNORECASE
    ))


def extract_document_preamble(document):
    """
    Extrait le préambule des textes juridiques originaux.

    - Loi tunisienne : formule introductive.
    - GDPR et AI Act : titre, visas et considérants.
    - Versions consolidées : aucun préambule extrait.
    """

    document_id = document.get("document_id", "")

    # Les versions consolidées ne possèdent pas de préambule
    # autonome dans le document de consolidation.
    if document_id in (
        "EU_AI_ACT_FR_CURRENT",
        "EU_AI_ACT_EN_CURRENT"
    ):
        return {
            "text": "",
            "start_page": None,
            "end_page": None,
            "character_count": 0,
            "status": "not_applicable",
            "reason": "Version consolidée : préambule non extrait."
        }

    pages = document.get("pages", [])

    if not pages:
        return {
            "text": "",
            "start_page": None,
            "end_page": None,
            "character_count": 0,
            "status": "failed",
            "reason": "Aucune page disponible."
        }

    full_text = "\n".join(
        page.get("text", "") for page in pages
    )

    start_marker = None
    end_marker = None

    if document_id == "TN_2004_63_FR":
        start_marker = re.search(
            r"(?im)^\s*Au nom du peuple\s*,?\s*$",
            full_text
        )

        end_marker = re.search(
            r"(?im)^\s*organique dont la teneur suit\s*:\s*$",
            full_text
        )

    elif document_id.startswith(("EU_GDPR", "EU_AI_ACT")):

        is_english = document_id.endswith("_EN")

        adoption_pattern = (
            r"(?im)^\s*HAVE ADOPTED THIS REGULATION\s*:\s*$"
            if is_english
            else r"(?im)^\s*ONT ADOPTÉ LE PRÉSENT RÈGLEMENT\s*:\s*$"
        )

        end_marker = re.search(adoption_pattern, full_text)

        # Le préambule commence au début du document :
        # titre, visas et considérants.
        start_marker = re.search(
            r"\S",
            full_text
        )

    if not start_marker or not end_marker:
        return {
            "text": "",
            "start_page": None,
            "end_page": None,
            "character_count": 0,
            "status": "failed",
            "reason": "Marqueur de début ou de fin introuvable."
        }

    preamble_text = full_text[
        start_marker.start():end_marker.end()
    ].strip()

    if not preamble_text:
        return {
            "text": "",
            "start_page": None,
            "end_page": None,
            "character_count": 0,
            "status": "failed",
            "reason": "Préambule vide."
        }

    # Déterminer les pages réellement concernées.
    start_page = None
    end_page = None
    current_position = 0

    for page in pages:
        page_text = page.get("text", "")
        page_start = current_position
        page_end = page_start + len(page_text)

        if (
            start_page is None
            and start_marker.start() < page_end
        ):
            start_page = page.get("page_number")

        if (
            end_marker.end() > page_start
            and end_marker.end() <= page_end
        ):
            end_page = page.get("page_number")

        current_position = page_end + 1

    return {
        "text": preamble_text,
        "start_page": start_page,
        "end_page": end_page,
        "character_count": len(preamble_text),
        "status": "passed",
        "reason": None
    }


def extract_document_closing(document):
    document_id = document.get("document_id")

    is_tunisian = document_id == "TN_2004_63_FR"
    is_european = document_id.startswith(("EU_GDPR", "EU_AI_ACT"))

    if not is_tunisian and not is_european:
        return None

    closing_lines = []
    capture = False
    stop = False

    for page in document["pages"]:
        for line in page["text"].splitlines():

            # Début de la clôture
            if not capture:
                if is_tunisian and is_tunisian_closing_start(line):
                    capture = True

                elif (
                    is_european
                    and is_eu_document_closing_start(document_id, line)
                ):
                    capture = True

            if not capture:
                continue

            # Ne jamais inclure les annexes dans la clôture
            if is_ai_act_annex_heading(document_id, line):
                stop = True
                break

            # Supprimer les pieds de page
            if is_document_footer_line(document_id, line):
                continue

            if is_tunisian and re.match(
                r"^\s*Page\s+\d+\s*$",
                line,
                re.IGNORECASE
            ):
                continue

            if line.strip():
                closing_lines.append(line.rstrip())

        if stop:
            break

    if not closing_lines:
        return None

    return "\n".join(closing_lines).strip()


def is_valid_article_heading(lines, index, match, is_tunisian):
    """
    Vérifie si une ligne correspond à un véritable titre d'article.
    """

    remainder = match["remainder"]

    # Pour la loi tunisienne, le contenu peut commencer
    # sur la même ligne que le numéro de l'article.
    if is_tunisian:
        return bool(remainder.strip())

    next_line = get_next_content_line(lines, index)
    previous_line = get_previous_content_line(lines, index)

    if not next_line:
        return False

    # Exclure les références situées dans les annexes.
    if next_line.lower().startswith("section "):
        return False

    # Exclure les références coupées sur plusieurs lignes.
    if previous_line.rstrip().endswith(","):
        return False

    if re.search(
        r"(?:\b(?:in|of|under|with|to)|"
        r"pursuant to|in accordance with|referred to in)"
        r"\s*[,;:]?$",
        previous_line,
        re.IGNORECASE
    ):
        return False

    if NUMBERED_PARAGRAPH.match(next_line):
        return False

    if SENTENCE_ENDING.search(next_line):
        return False

    if len(next_line.split()) > 25:
        return False

    return True

# ============================================================
# DÉTECTION DES ARTICLES
# ============================================================

def detect_articles(document):

    document_id = document["document_id"]
    is_tunisian = document.get("country") == "TN"

    articles = []
    current_article = None

    for page in document["pages"]:

        page_number = page["page_number"]
        lines = page["text"].splitlines()

        for index, line in enumerate(lines):

            match = get_article_match(line, is_tunisian)

            if not match:
                continue

            if not is_valid_article_heading(
                lines,
                index,
                match,
                is_tunisian
            ):
                continue

            # Fermer l'article précédent
            if current_article is not None:

                current_article["text"] = (
                    "\n".join(current_article["text_lines"]).strip()
                )

                current_article["end_page"] = previous_page

                del current_article["text_lines"]

                articles.append(current_article)

            article_number = match["number"]

            current_article = {
                "article_id": (
                    f"{document_id}_ARTICLE_{article_number.upper()}"
                ),
                "article_number": match["original_number"],
                "article_number_normalized": article_number,
                "text_lines": [],
                "start_page": page_number,
                "end_page": page_number,
            }

            # Conserver le titre et le reste de la ligne.
            current_article["text_lines"].append(line.rstrip())

        # Ajouter le contenu de la page à l'article en cours.
        if current_article is not None:

            # Les lignes ont déjà été parcourues pour détecter
            # les nouveaux articles. On récupère ici le contenu
            # à partir du dernier titre détecté.
            if not current_article["text_lines"]:
                current_article["text_lines"].extend(lines)

        previous_page = page_number

    # Fermer le dernier article
    if current_article is not None:

        current_article["text"] = (
            "\n".join(current_article["text_lines"]).strip()
        )

        current_article["end_page"] = previous_page

        del current_article["text_lines"]

        articles.append(current_article)

    return articles


def is_ai_act_article_113_end(document_id, article_number, text_lines):
    """
    Detects the legal end of Article 113 in the four AI Act documents.
    Excludes signatures, publication metadata and annexes.
    """

    if not document_id.startswith("EU_AI_ACT"):
        return False

    if article_number != "113":
        return False

    recent_text = " ".join(text_lines[-10:])
    recent_text = re.sub(r"\s+", " ", recent_text)

    french_end = re.search(
        r"Le présent règlement est obligatoire dans tous ses éléments "
        r"et directe\s*ment applicable dans tout État membre",
        recent_text,
        re.IGNORECASE
    )

    english_end = re.search(
        r"This Regulation shall be binding in its entirety "
        r"and directly applicable in all Member States",
        recent_text,
        re.IGNORECASE
    )

    return bool(french_end or english_end)

# ============================================================
# EXTRACTION CORRIGÉE DU CONTENU
# ============================================================




def extract_articles(document):
    document_id = document["document_id"]
    is_tunisian = document.get("country") == "TN"

    articles = []
    current_article = None

    def close_current_article():
        """Finalise et ajoute l'article en cours."""
        nonlocal current_article

        if current_article is None:
            return

        current_article["text"] = "\n".join(
            current_article.pop("text_lines")
        ).strip()

        if current_article["text"]:
            articles.append(current_article)

        current_article = None

    for page in document["pages"]:
        page_number = page["page_number"]
        lines = page["text"].splitlines()

        for index, line in enumerate(lines):

            # 1. Ignorer les pieds de page du GDPR.
            if is_document_footer_line(document_id, line):
             continue

            # 2. Arrêter l'article avant le prochain chapitre.
            if not is_tunisian and is_chapter_heading(line):
                close_current_article()
                continue

            # 3. Arrêter l'Article 105 tunisien avant
            #    la formule officielle de promulgation.
            if (
                is_tunisian
                and current_article is not None
                and current_article["article_number_normalized"] == "105"
                and is_tunisian_closing_start(line)
            ):
                close_current_article()
                continue
            if (
                not is_tunisian
                and current_article is not None
                and is_eu_document_closing_start(document_id, line)
        ):
              close_current_article()
              continue

            # 4. Détecter un nouveau titre d'article.
            match = get_article_match(line, is_tunisian)

            is_heading = (
                match is not None
                and is_valid_article_heading(
                    lines, index, match, is_tunisian
                )
            )

            if is_heading:

                # Fermer l'article précédent.
                close_current_article()

                number = match["number"]

                current_article = {
                    "article_id": (
                        f"{document_id}_ARTICLE_{number.upper()}"
                    ),
                    "article_number": match["original_number"],
                    "article_number_normalized": number,
                    "start_page": page_number,
                    "end_page": page_number,
                    "text_lines": [line.rstrip()],
                }

            elif current_article is not None:

                current_article["text_lines"].append(line.rstrip())
                current_article["end_page"] = page_number


    # Fermer le dernier article.
    close_current_article()

    return articles


# ============================================================
# VALIDATION
# ============================================================

def validate_articles(document_id, articles):

    errors = []

    numbers = [
        article["article_number_normalized"]
        for article in articles
    ]

    duplicates = [
        number
        for number, count in Counter(numbers).items()
        if count > 1
    ]

    if duplicates:
        errors.append(f"Numéros dupliqués : {duplicates}")

    empty_articles = [
        article["article_number"]
        for article in articles
        if not article.get("text", "").strip()
    ]

    if empty_articles:
        errors.append(f"Articles vides : {empty_articles}")

    expected = EXPECTED_ARTICLES.get(document_id)

    if expected is not None and len(articles) != expected:
        errors.append(
            f"Nombre incorrect : {len(articles)} "
            f"(attendu : {expected})"
        )

    return errors


# ============================================================
# SAUVEGARDE
# ============================================================

def process_document(json_path):

    print("\n" + "=" * 65)
    print(f"DOCUMENT : {json_path.name}")
    print("=" * 65)

    with open(json_path, "r", encoding="utf-8") as file:
        document = json.load(file)

    document_id = document["document_id"]

    # Extraction des articles
    articles = extract_articles(document)

    # Validation des articles
    errors = validate_articles(document_id, articles)

    # Métadonnées du document, sans les pages
    metadata = {
        key: value
        for key, value in document.items()
        if key != "pages"
    }

       # Préambule du document
    document_preamble = extract_document_preamble(document)

    # Formule officielle de clôture du document
    document_closing = extract_document_closing(document)

    # Structure JSON finale
    output = {
        "document_metadata": metadata,
        "document_preamble": document_preamble,
        "document_closing": document_closing,
        "article_count": len(articles),
        "articles": articles,
        "validation": {
            "status": "passed" if not errors else "failed",
            "errors": errors,
        },
    }

    # Sauvegarde
    output_path = OUTPUT_DIR / f"{document_id}.json"

    with open(output_path, "w", encoding="utf-8") as file:
        json.dump(
            output,
            file,
            ensure_ascii=False,
            indent=4
        )

    print(f"Articles détectés : {len(articles)}")
    print(f"Fichier créé : {output_path}")

    if errors:
        print("VALIDATION : ÉCHEC")

        for error in errors:
            print(f" - {error}")

    else:
        print("VALIDATION : OK")

    return len(articles), not errors



# ============================================================
# MAIN
# ============================================================

def main():

    print("=" * 65)
    print("ARTICLE EXTRACTION - COMPLIANCE COPILOT")
    print("=" * 65)

    json_files = sorted(INPUT_DIR.glob("*.json"))

    if not json_files:
        print("Aucun fichier JSON trouvé.")
        return

    total_documents = 0
    successful_documents = 0

    for json_path in json_files:

        total_documents += 1

        try:
            _, success = process_document(json_path)

            if success:
                successful_documents += 1

        except Exception as error:
            print(f"ERREUR : {json_path.name}")
            print(error)

    print("\n" + "=" * 65)
    print("RÉSUMÉ")
    print("=" * 65)

    print(f"Documents traités : {total_documents}")
    print(f"Documents validés : {successful_documents}")
    print(
        f"Documents à vérifier : "
        f"{total_documents - successful_documents}"
    )


if __name__ == "__main__":
    main()
