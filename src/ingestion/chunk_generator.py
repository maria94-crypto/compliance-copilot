
import json
from pathlib import Path
import tiktoken
import re

# ============================================================
# 1. CONFIGURATION DES CHEMINS
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

MANIFEST_PATH = PROJECT_ROOT / "data" / "document_manifest.json"

ARTICLES_DIR = PROJECT_ROOT / "data" / "processed" / "articles"
ANNEXES_DIR = PROJECT_ROOT / "data" / "processed" / "annexes"

OUTPUT_DIR = PROJECT_ROOT / "data" / "processed" / "chunks"

OUTPUT_PATH = OUTPUT_DIR / "legal_chunks.json"


# ============================================================
# 2. CONFIGURATION DU CHUNKING
# ============================================================

# Tokenizer provisoire pour mesurer la taille des textes.
# Nous pourrons l'adapter lorsque le modèle d'embedding sera choisi.

ENCODING = tiktoken.get_encoding("cl100k_base")

TARGET_CHUNK_SIZE = 700
MAX_CHUNK_SIZE = 1000
CHUNK_OVERLAP = 80

# ============================================================
# 3. CHARGEMENT DES DONNÉES
# ============================================================

def load_json(path):
    """Charge un fichier JSON en UTF-8."""
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def load_manifest():
    """Charge la liste des documents du corpus."""
    documents = load_json(MANIFEST_PATH)

    if not isinstance(documents, list):
        raise ValueError("Le manifest doit contenir une liste de documents.")

    return documents


def count_tokens(text):
    """Compte les tokens d'un texte."""
    return len(ENCODING.encode(text))


def split_into_tokens(text):
    """Convertit un texte en séquence de tokens."""
    return ENCODING.encode(text)


def decode_tokens(tokens):
    """Convertit une séquence de tokens en texte."""
    return ENCODING.decode(tokens)


# ============================================================
# 4. EXTRACTION DE LA STRUCTURE DES ARTICLES
# ============================================================



def split_article_into_units(article_text):
    """
    Sépare un article en en-tête et unités juridiques.
    Reconnaît :
    - Les paragraphes numérotés : 1. / 2.
    - Les définitions numérotées : 1) / 2)
    - Les définitions dont le numéro et le texte sont sur la même ligne.
    """
    lines = article_text.splitlines(keepends=True)

    paragraph_pattern = re.compile(
       r"^\s*\d{1,3}(?:\s+(?:bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies))?\.\s*$",
       re.IGNORECASE
    )

    definition_pattern = re.compile(
        r"^\s*(?:\(\d{1,3}\)|\d{1,3}\))\s*.*$"
    )

    paragraph_positions = []

    for index, line in enumerate(lines):
        clean_line = line.strip()

        if (
            paragraph_pattern.match(clean_line)
            or definition_pattern.match(clean_line)
        ):
            paragraph_positions.append(index)

    if not paragraph_positions:
        return article_text, []

    first_position = paragraph_positions[0]

    header = "".join(
        lines[:first_position]
    ).rstrip("\r\n")

    units = []

    for i, start in enumerate(paragraph_positions):
        end = (
            paragraph_positions[i + 1]
            if i + 1 < len(paragraph_positions)
            else len(lines)
        )

        unit = "".join(
            lines[start:end]
        ).rstrip("\r\n")

        if unit:
            units.append(unit)

    return header, units





def split_lettered_subpoints(unit):
    """
    Découpe les sous-points alphabétiques dans leur ordre logique.

    Reconnaît les deux formes :
    a) / (a)

    Gère :
    - Les listes classiques : a, b, c, d...
    - Les subdivisions particulières : a, b, ba, bb, c...
    - Les marqueurs seuls sur une ligne.
    
    Préserve exactement le texte original.
    """

    lines = unit.splitlines(keepends=True)

    positions = []
    letters = list("abcdefghijklmnopqrstuvwxyz")

    expected_index = 0
    special_state = 0

    pattern = re.compile(
        r"^\s*(?:\(([a-z]{1,2})\)|([a-z]{1,2})\))\s*"
    )

    for index, line in enumerate(lines):

        match = pattern.match(line)

        if not match:
            continue

        detected = match.group(1) or match.group(2)

        # Après a), b), on accepte soit c), soit ba), bb), c)
        if special_state == 1:

            if detected == "bb":
                positions.append(index)
                special_state = 2
                continue

            if detected == "c":
                positions.append(index)
                expected_index = 3
                special_state = 0
                continue

            continue

        if special_state == 2:

            if detected == "c":
                positions.append(index)
                expected_index = 3
                special_state = 0

            continue

        if expected_index >= len(letters):
            continue

        expected = letters[expected_index]

        if detected == expected:
            positions.append(index)
            expected_index += 1

        elif expected_index == 2 and detected == "ba":
            positions.append(index)
            special_state = 1

    if len(positions) <= 1:
        return [unit]

    boundaries = [0] + positions[1:] + [len(lines)]

    parts = []

    for i in range(len(boundaries) - 1):

        part = "".join(
            lines[boundaries[i]:boundaries[i + 1]]
        )

        if part:
            parts.append(part)

    return parts

def split_text_into_sentences(text):
    """
    Découpe un texte aux frontières des phrases.

    Les séparateurs restent dans le texte :
    la concaténation des parties restitue exactement
    le texte initial.
    """

    boundaries = []

    pattern = re.compile(
        r"(?<=[.!?])(?=\s+[A-Z0-9“‘])"
    )

    for match in pattern.finditer(text):
        boundaries.append(match.start())

    if not boundaries:
        return [text]

    parts = []
    start = 0

    for boundary in boundaries:
        part = text[start:boundary]

        if part:
            parts.append(part)

        start = boundary

    if start < len(text):
        parts.append(text[start:])

    return parts


def split_oversized_unit(unit):
    """
    Découpe une unité trop longue.

    Priorité :
    1. Sous-points alphabétiques.
    2. Frontières des phrases.

    Ne coupe jamais arbitrairement au milieu des tokens.
    """

    if count_tokens(unit) <= TARGET_CHUNK_SIZE:
        return [unit]

    subpoints = split_lettered_subpoints(unit)

    if len(subpoints) > 1:
        return subpoints

    sentences = split_text_into_sentences(unit)

    if len(sentences) > 1:
        return sentences

    return [unit]



# ============================================================
# 8. EXTRACTION DU TITRE D'UN ARTICLE
# ============================================================

def extract_article_title(header):
    """
    Extrait le titre placé après le numéro de l'article.
    Retourne None si aucun titre identifiable n'est présent.
    """

    lines = [
        line.strip()
        for line in header.splitlines()
        if line.strip()
    ]

    if len(lines) >= 2:
        return lines[1]

    return None



# ============================================================
# 5. CONSTRUCTION DES CHUNKS
# ============================================================




def build_text_chunks(header, units):
    """
    Construit les chunks selon la structure juridique.

    - Regroupe les unités jusqu'à 700 tokens.
    - Découpe les longues unités par sous-points.
    - Utilise les phrases en deuxième recours.
    - Respecte la limite maximale de 1000 tokens.
    """

    # Cas particulier : article sans paragraphes numérotés
    if not units:

        if not header:
            return []

        if count_tokens(header) <= TARGET_CHUNK_SIZE:
            return [header]

        lines = header.splitlines(keepends=True)

        if len(lines) < 3:
            raise ValueError(
                "Impossible d'identifier le titre et le contenu de l'article."
            )

        article_context = "".join(lines[:2]).strip()
        article_body = "".join(lines[2:])

        units = split_oversized_unit(article_body)

        if len(units) <= 1:
            raise ValueError(
                f"Article sans unités suffisamment découpables : "
                f"{count_tokens(header)} tokens."
            )

        header = article_context

    chunks = []
    current_units = []

    def make_chunk(selected_units):
        body = "\n".join(selected_units)

        if header:
            return f"{header}\n{body}"

        return body

    # Préparer les unités selon leur structure juridique
    expanded_units = []

    for unit in units:

        if count_tokens(unit) > TARGET_CHUNK_SIZE:

            subunits = split_oversized_unit(unit)

            expanded_units.extend(subunits)

        else:
            expanded_units.append(unit)

    # Regrouper les unités sans dépasser les limites
    for unit in expanded_units:

        candidate_units = current_units + [unit]
        candidate_text = make_chunk(candidate_units)

        if count_tokens(candidate_text) <= TARGET_CHUNK_SIZE:
            current_units.append(unit)
            continue

        if current_units:
            chunks.append(make_chunk(current_units))
            current_units = []

        single_text = make_chunk([unit])

        if count_tokens(single_text) > MAX_CHUNK_SIZE:
            raise ValueError(
                f"Unité juridique trop longue : "
                f"{count_tokens(single_text)} tokens, "
                "même après découpage secondaire."
            )

        current_units.append(unit)

    if current_units:
        chunks.append(make_chunk(current_units))

    # Vérification finale
    for index, chunk in enumerate(chunks, start=1):

        tokens = count_tokens(chunk)

        if tokens > MAX_CHUNK_SIZE:
            raise ValueError(
                f"Chunk {index} dépasse la limite : {tokens} tokens."
            )

    return chunks



# ============================================================
# 6. DÉCOUPAGE DES UNITÉS JURIDIQUES TROP LONGUES
# ============================================================



def split_long_unit(unit):
    """
    Découpe une unité longue en blocs de phrases.
    Utilise les positions originales pour préserver le texte.
    Le chevauchement est basé sur des phrases entières.
    """

    if count_tokens(unit) <= MAX_CHUNK_SIZE:
        return [unit]

    sentence_pattern = re.compile(
        r".*?[.!?](?:[»”\"']*)?(?=\s|$)",
        re.DOTALL
    )

    sentences = [
        (match.start(), match.end())
        for match in sentence_pattern.finditer(unit)
    ]

    if not sentences:
        return [unit]

    # Ajouter le texte restant après la dernière phrase
    last_end = sentences[-1][1]

    if last_end < len(unit):
        sentences.append((last_end, len(unit)))

    parts = []
    start_index = 0

    while start_index < len(sentences):

        end_index = start_index
        best_end = start_index

        while end_index < len(sentences):
            candidate_start = sentences[start_index][0]
            candidate_end = sentences[end_index][1]

            candidate = unit[candidate_start:candidate_end]

            if count_tokens(candidate) > TARGET_CHUNK_SIZE:
                break

            best_end = end_index
            end_index += 1

        # Une phrase peut dépasser la taille cible :
        # on la conserve entière.
        if best_end < start_index:
            best_end = start_index

        chunk_start = sentences[start_index][0]
        chunk_end = sentences[best_end][1]

        parts.append(unit[chunk_start:chunk_end])

        if best_end == len(sentences) - 1:
            break

        # Calculer le début du prochain bloc avec un overlap
        next_start = best_end + 1
        overlap_start = next_start
        overlap_tokens = 0

        for index in range(best_end, start_index - 1, -1):
            sentence_start, sentence_end = sentences[index]
            sentence_text = unit[sentence_start:sentence_end]
            sentence_tokens = count_tokens(sentence_text)

            if overlap_tokens + sentence_tokens > CHUNK_OVERLAP:
                break

            overlap_tokens += sentence_tokens
            overlap_start = index

        if overlap_start <= start_index:
         start_index = next_start
        else:
         start_index = overlap_start

    return parts


# ============================================================
# 7. CONSTRUCTION DES MÉTADONNÉES
# ============================================================

def build_chunk_metadata(
    document,
    content_type,
    start_page,
    end_page,
    article_number=None,
    article_title=None,
    annex_number=None,
    section=None
):
    """
    Construit les métadonnées communes de chaque chunk.
    Les valeurs proviennent du manifest et du document source.
    """

    return {
        "country": document["country"],
        "law": document["law"],
        "language": document["language"],
        "document_status": document["status"],
        "source": document["source"],
        "publication_date": document["publication_date"],
        "consolidated_date": document.get("consolidated_date"),
        "content_type": content_type,
        "article_number": article_number,
        "article_title": article_title,
        "annex_number": annex_number,
        "section": section,
        "start_page": start_page,
        "end_page": end_page
    }

def generate_article_chunks(document, article_data):
    """
    Génère les chunks de tous les articles d'un document.
    """
    all_chunks = []

    for article in article_data["articles"]:
        article_number = article["article_number"]
        article_text = article["text"]

        header, units = split_article_into_units(article_text)

        text_chunks = build_text_chunks(header, units)
        article_title = extract_article_title(header)

        for index, chunk_text in enumerate(text_chunks, start=1):
            metadata = build_chunk_metadata(
                document=document,
                content_type="article",
                start_page=article["start_page"],
                end_page=article["end_page"],
                article_number=str(article_number),
                article_title=article_title
            )

            chunk = {
                "chunk_id": (
                    f'{document["document_id"]}_'
                    f'ARTICLE_{article_number}_'
                    f'CHUNK_{index:03d}'
                ),
                "document_id": document["document_id"],
                "metadata": metadata,
                "text": chunk_text
            }

            all_chunks.append(chunk)

    return all_chunks


def generate_preamble_chunks(document, article_data):
    """
    Génère les chunks du préambule : titre, visas et considérants.
    Les marqueurs numériques servent uniquement de frontières
    techniques. Le contenu juridique est conservé.
    """
    preamble_data = article_data.get("document_preamble", {})

    status = preamble_data.get("status")
    preamble = preamble_data.get("text", "")

    if status == "not_applicable":
        return []

    if status != "passed":
        raise ValueError(
            f"Préambule non validé pour {document['document_id']} : {status}"
        )

    if not preamble.strip():
        raise ValueError(
            f"Préambule vide pour {document['document_id']}"
        )

    header = ""
    units = []

    if document["document_id"] == "TN_2004_63_FR":
        # La loi tunisienne utilise des paragraphes séparés par des lignes vides.
        units = [
            part.strip()
            for part in re.split(r"\n\s*\n", preamble)
            if part.strip()
        ]

    else:
        # Les marqueurs (1), (2), etc. servent de frontières techniques.
        marker_pattern = re.compile(
            r"(?m)^[ \t]*\(\d+\)[ \t]*$"
        )

        matches = list(marker_pattern.finditer(preamble))

        if matches:
            # Titre et visas avant le premier marqueur.
            header = preamble[:matches[0].start()].strip()

            # Chaque bloc commence par son marqueur.
            for index, match in enumerate(matches):
                end = (
                    matches[index + 1].start()
                    if index + 1 < len(matches)
                    else len(preamble)
                )

                unit = preamble[match.start():end].strip()

                if unit:
                    units.append(unit)
        else:
            units = [preamble.strip()]

    if not units:
        raise ValueError(
            f"Aucun bloc extrait du préambule : {document['document_id']}"
        )

    preamble_units = ([header] if header else []) + units

    text_chunks = build_text_chunks("", preamble_units)

    all_chunks = []

    for index, chunk_text in enumerate(text_chunks, start=1):
        metadata = build_chunk_metadata(
            document=document,
            content_type="preamble",
            start_page=preamble_data.get("start_page"),
            end_page=preamble_data.get("end_page")
        )

        chunk = {
            "chunk_id": (
                f'{document["document_id"]}_'
                f'PREAMBLE_CHUNK_{index:03d}'
            ),
            "document_id": document["document_id"],
            "metadata": metadata,
            "text": chunk_text
        }

        all_chunks.append(chunk)

    return all_chunks


def generate_closing_chunks(document, article_data):
    """
    Génère le chunk de clôture officielle du document.
    Supprime uniquement le marqueur éditorial isolé ▼B.
    """
    closing = article_data.get("document_closing")

    if not closing or not closing.strip():
        return []

    # Suppression du seul marqueur ▼B lorsqu'il occupe une ligne isolée.
    closing = re.sub(
        r"(?m)^[ \t]*▼B[ \t]*$",
        "",
        closing
    ).strip()

    if not closing:
        return []

    text_chunks = build_text_chunks("", [closing])

    all_chunks = []

    for index, chunk_text in enumerate(text_chunks, start=1):
        metadata = build_chunk_metadata(
            document=document,
            content_type="document_closing",
            start_page=None,
            end_page=None
        )

        chunk = {
            "chunk_id": (
                f'{document["document_id"]}_'
                f'CLOSING_CHUNK_{index:03d}'
            ),
            "document_id": document["document_id"],
            "metadata": metadata,
            "text": chunk_text
        }

        all_chunks.append(chunk)

    return all_chunks


def split_annex_into_units(annex_text):
    """
    Découpe une annexe selon ses points juridiques principaux.

    Reconnaît :
    - 1. Introduction (numéro et titre sur la même ligne)
    - 1. suivi d'un titre sur la ligne suivante
    - Section A., Section B., etc.

    Les sous-sections décimales (3.1., 3.2.)
    restent attachées à leur point principal.
    """

    pattern = re.compile(
        r"(?m)^[ \t]*(?:"
        # Numéro seul sur une ligne
        r"(?P<standalone>\d{1,2})\.[ \t]*$"
        r"|"
        # Numéro suivi de texte sur la même ligne
        r"(?P<number>\d{1,2})\.(?=[ \t]+\D)"
        r"|"
        # Sections A, B, C...
        r"(?P<section>Section\s+[A-Z]\s*[.\-–])"
        r")"
    )

    matches = list(pattern.finditer(annex_text))

    if not matches:
        return annex_text.strip(), []

    header = annex_text[:matches[0].start()].strip()

    units = []

    for index, match in enumerate(matches):
        start = match.start()

        end = (
            matches[index + 1].start()
            if index + 1 < len(matches)
            else len(annex_text)
        )

        unit = annex_text[start:end].strip()

        if unit:
            units.append(unit)

    return header, units





def generate_annex_chunks(document, annex_data):
    all_chunks = []

    for annex in annex_data["annexes"]:
        annex_number = annex["annex_number"]
        annex_text = annex["text"]

        # Découpage adapté à la structure des annexes
        header, units = split_annex_into_units(annex_text)

        # Annexes sans numérotation principale
        if not units:
            units = [annex_text]
            header = ""

        expanded_units = []

        for unit in units:

            # Découpage secondaire uniquement si nécessaire
            if count_tokens(unit) > TARGET_CHUNK_SIZE:
                smaller_units = split_oversized_unit(unit)
                expanded_units.extend(smaller_units)
            else:
                expanded_units.append(unit)

        text_chunks = build_text_chunks(header, expanded_units)

        for index, chunk_text in enumerate(text_chunks, start=1):

            metadata = build_chunk_metadata(
                document=document,
                content_type="annex",
                start_page=annex["start_page"],
                end_page=annex["end_page"],
                annex_number=str(annex_number),
                section=annex.get("title")
            )

            chunk = {
                "chunk_id": (
                    f'{document["document_id"]}_ANNEX_'
                    f'{annex_number}_CHUNK_{index:03d}'
                ),
                "document_id": document["document_id"],
                "metadata": metadata,
                "text": chunk_text
            }

            all_chunks.append(chunk)

    return all_chunks




def split_decimal_subsections(text):
    """
    Découpe une unité d'annexe selon les sous-sections numériques :
    4.1., 4.2., 4.3., etc.

    Le texte précédant la première sous-section (par exemple
    '4. Contrôle de la documentation technique') est conservé
    avec la première sous-section.
    """

    pattern = re.compile(
        r"(?m)^[ \t]*\d+\.\d+\.(?=\s|$)"
    )

    matches = list(pattern.finditer(text))

    if len(matches) < 2:
        return [text]

    prefix = text[:matches[0].start()].strip()

    subsections = []

    for index, match in enumerate(matches):
        start = match.start()
        end = (
            matches[index + 1].start()
            if index + 1 < len(matches)
            else len(text)
        )

        subsection = text[start:end].strip()

        if index == 0 and prefix:
            subsection = prefix + "\n" + subsection

        if subsection:
            subsections.append(subsection)

    return subsections




def generate_all_chunks():
    """
    Génère le corpus complet à partir du manifest :
    préambules, articles, clôtures et annexes.
    """
    documents = load_manifest()
    all_chunks = []

    for document in documents:
        document_id = document["document_id"]

        print(f"\nTraitement : {document_id}")

        article_path = ARTICLES_DIR / f"{document_id}.json"
        article_data = load_json(article_path)

        # 1. Préambule
        preamble_chunks = generate_preamble_chunks(
            document,
            article_data
        )

        all_chunks.extend(preamble_chunks)
        print("Chunks préambule :", len(preamble_chunks))

        # 2. Articles
        article_chunks = generate_article_chunks(
            document,
            article_data
        )

        all_chunks.extend(article_chunks)
        print("Chunks articles :", len(article_chunks))

        # 3. Formule officielle de clôture
        closing_chunks = generate_closing_chunks(
            document,
            article_data
        )

        all_chunks.extend(closing_chunks)
        print("Chunks clôture :", len(closing_chunks))

        # 4. Annexes
        annex_path = ANNEXES_DIR / f"{document_id}.json"

        if annex_path.exists():
            annex_data = load_json(annex_path)

            annex_chunks = generate_annex_chunks(
                document,
                annex_data
            )

            all_chunks.extend(annex_chunks)
            print("Chunks annexes :", len(annex_chunks))

    return all_chunks

def save_chunks(chunks):
    """
    Sauvegarde le corpus final au format JSON.
    """
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    with open(OUTPUT_PATH, "w", encoding="utf-8") as file:
        json.dump(
            chunks,
            file,
            ensure_ascii=False,
            indent=4
        )

    print(f"\nFichier généré : {OUTPUT_PATH}")
    print("Nombre total de chunks :", len(chunks))


def main():
    chunks = generate_all_chunks()
    save_chunks(chunks)


if __name__ == "__main__":
    main()

