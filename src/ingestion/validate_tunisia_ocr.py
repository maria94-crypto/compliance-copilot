
from pathlib import Path
import re

BASE_DIR = Path(__file__).resolve().parents[2]

files = {
    "OCR": BASE_DIR / "data/processed/loi_2004_63_ocr.txt",
    "CLEAN": BASE_DIR / "data/processed/loi_2004_63_clean.txt"
}

for name, path in files.items():
    text = path.read_text(encoding="utf-8")

    pages = re.findall(r"===== PAGE (\d+) =====", text)
    articles = re.findall(
        r"(?im)^\s*(?:Article premier|Art\.\s*\d+)\s*[.\-–]?",
        text
    )

    control_chars = [
        char for char in text
        if ord(char) < 32 and char not in "\n\r\t"
    ]

    print("\n" + "=" * 50)
    print(f"DOCUMENT : {name}")
    print("=" * 50)

    print("Nombre de caractères :", len(text))
    print("Nombre de pages :", len(pages))
    print("Pages détectées :", pages)
    print("Nombre d'articles détectés :", len(articles))
    print("Caractères de contrôle :", len(control_chars))
    print("Texte vide :", not bool(text.strip()))
