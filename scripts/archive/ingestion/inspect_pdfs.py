
from pathlib import Path
import fitz

# Racine du projet
BASE_DIR = Path(__file__).resolve().parents[2]

# Dossier contenant les PDF
DATA_DIR = BASE_DIR / "data" / "raw"


def inspect_pdf(pdf_path):

    print("\n" + "=" * 60)
    print(f"DOCUMENT : {pdf_path.name}")
    print("=" * 60)

    try:
        document = fitz.open(pdf_path)

        print(f"Nombre de pages : {len(document)}")

        total_characters = 0

        for page_number, page in enumerate(document):

            text = page.get_text("text")

            character_count = len(text.strip())
            total_characters += character_count

            print(
                f"Page {page_number + 1} : "
                f"{character_count} caractères"
            )

            if page_number == 0:
                print("\nAperçu du texte :")
                print(text[:500])

        print("\nTotal des caractères :", total_characters)

        if total_characters == 0:
            print("ATTENTION : PDF probablement scanné.")
        else:
            print("Extraction textuelle disponible.")

        document.close()

    except Exception as error:
        print(f"Erreur : {error}")


def main():

    pdf_files = list(DATA_DIR.rglob("*.pdf"))

    if not pdf_files:
        print("Aucun PDF trouvé dans data/raw/")
        return

    print(f"{len(pdf_files)} document(s) trouvé(s).")

    for pdf_path in pdf_files:
        inspect_pdf(pdf_path)


if __name__ == "__main__":
    main()
