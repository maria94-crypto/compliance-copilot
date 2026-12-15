from pathlib import Path

path = Path("data/processed/loi_2004_63_ocr.txt")

text = path.read_text(encoding="utf-8")

print("=== DIAGNOSTIC ENCODAGE ===")

for i, char in enumerate(text):
    if char in "ÃÂ":
        print(
            f"Position : {i} | "
            f"Caractère : {repr(char)} | "
            f"Contexte : {repr(text[max(0, i-15):i+25])}"
        )

print("\n=== APERÇU ORIGINAL ===")
print(text[-1500:])