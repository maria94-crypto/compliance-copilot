
import json
from pathlib import Path

import faiss
import numpy as np


# ============================================================
# CHEMINS
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

EMBEDDINGS_PATH = (
    PROJECT_ROOT / "data" / "embeddings" / "legal_embeddings.npz"
)

METADATA_PATH = (
    PROJECT_ROOT / "data" / "embeddings" / "legal_chunks_metadata.json"
)

INDEX_OUTPUT_PATH = (
    PROJECT_ROOT / "data" / "vector_store" / "legal_faiss.index"
)

MAPPING_OUTPUT_PATH = (
    PROJECT_ROOT / "data" / "vector_store" / "legal_chunks_mapping.json"
)


# ============================================================
# CHARGEMENT DES DONNÉES
# ============================================================

def load_embeddings():
    data = np.load(EMBEDDINGS_PATH)

    embeddings = data["embeddings"].astype(np.float32)

    print("Embeddings chargés :", embeddings.shape)

    return embeddings


def load_metadata():
    with open(METADATA_PATH, "r", encoding="utf-8") as file:
        metadata = json.load(file)

    print("Métadonnées chargées :", len(metadata))

    return metadata


# ============================================================
# VALIDATION
# ============================================================

def validate_data(embeddings, metadata):
    if len(embeddings) != len(metadata):
        raise ValueError(
            "Le nombre d'embeddings ne correspond pas "
            "au nombre de métadonnées."
        )

    if embeddings.ndim != 2:
        raise ValueError("Les embeddings doivent être une matrice 2D.")

    if embeddings.shape[1] != 1024:
        raise ValueError("La dimension des embeddings doit être 1024.")

    if not np.isfinite(embeddings).all():
        raise ValueError("Les embeddings contiennent des valeurs invalides.")

    norms = np.linalg.norm(embeddings, axis=1)

    if not np.allclose(norms, 1.0, atol=0.01):
        raise ValueError("Certains embeddings ne sont pas normalisés.")

    for index, item in enumerate(metadata):
        if item.get("index") != index:
            raise ValueError(
                f"Ordre incorrect dans les métadonnées à l'index {index}."
            )

        if not item.get("chunk_id"):
            raise ValueError(f"chunk_id manquant à l'index {index}.")

        if not item.get("text"):
            raise ValueError(f"Texte manquant à l'index {index}.")

    print("Validation des données : RÉUSSIE")


# ============================================================
# CONSTRUCTION DE L'INDEX FAISS
# ============================================================

def build_index(embeddings):
    dimension = embeddings.shape[1]

    index = faiss.IndexFlatIP(dimension)

    index.add(embeddings)

    print("Index FAISS construit.")
    print("Nombre de vecteurs :", index.ntotal)
    print("Dimension :", dimension)

    return index


# ============================================================
# SAUVEGARDE
# ============================================================

def save_index(index, metadata):
    INDEX_OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    faiss.write_index(index, str(INDEX_OUTPUT_PATH))

    with open(
        MAPPING_OUTPUT_PATH,
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(metadata, file, ensure_ascii=False, indent=2)

    print("\nFichiers sauvegardés :")
    print(INDEX_OUTPUT_PATH)
    print(MAPPING_OUTPUT_PATH)


# ============================================================
# MAIN
# ============================================================

def main():
    print("========== CONSTRUCTION DE L'INDEX FAISS ==========\n")

    embeddings = load_embeddings()
    metadata = load_metadata()

    validate_data(embeddings, metadata)

    index = build_index(embeddings)

    save_index(index, metadata)

    print("\n========== TERMINÉ ==========")


if __name__ == "__main__":
    main()
