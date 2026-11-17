
import json
from pathlib import Path

import faiss
import numpy as np
from FlagEmbedding import BGEM3FlagModel


# ============================================================
# CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

INDEX_PATH = (
    PROJECT_ROOT / "data" / "vector_store" / "legal_faiss.index"
)

MAPPING_PATH = (
    PROJECT_ROOT / "data" / "vector_store" / "legal_chunks_mapping.json"
)

MODEL_NAME = "BAAI/bge-m3"

TOP_K = 5
MAX_LENGTH = 2048


# ============================================================
# MOTEUR DE RECHERCHE
# ============================================================

class LegalSearchEngine:

    def __init__(self):

        print("Chargement de l'index FAISS...")

        self.index = faiss.read_index(str(INDEX_PATH))

        with open(MAPPING_PATH, "r", encoding="utf-8") as file:
            self.metadata = json.load(file)

        if self.index.ntotal != len(self.metadata):
            raise ValueError(
                "L'index et les métadonnées ne sont pas alignés."
            )

        print("Index chargé :", self.index.ntotal, "vecteurs")

        print("Chargement du modèle BGE-M3...")

        self.model = BGEM3FlagModel(
            MODEL_NAME,
            use_fp16=False,
            device="cpu"
        )

        print("Modèle chargé avec succès.")

    # --------------------------------------------------------
    # ENCODAGE DE LA QUESTION
    # --------------------------------------------------------

    def encode_query(self, question):

        output = self.model.encode(
            [question],
            batch_size=1,
            max_length=MAX_LENGTH,
            return_dense=True,
            return_sparse=False,
            return_colbert_vecs=False
        )

        query_vector = np.asarray(
            output["dense_vecs"],
            dtype=np.float32
        )

        return query_vector

    # --------------------------------------------------------
    # RECHERCHE VECTORIELLE
    # --------------------------------------------------------

    
    
    
    def search(
        self,
        question,
        top_k=TOP_K,
        document_ids=None,
        languages=None,
        laws=None,
        content_types=None,
        document_status=None
    ):
        if not isinstance(question, str) or not question.strip():
            raise ValueError("La question ne peut pas être vide.")

        if top_k < 1:
            raise ValueError("top_k doit être supérieur ou égal à 1.")

        valid_document_statuses = {
            "original",
            "consolidated",
            "official_text"
        }

        if (
            document_status is not None
            and document_status not in valid_document_statuses
        ):
            raise ValueError(
                "document_status doit être 'original', "
                "'consolidated', 'official_text' ou None."
            )

        query_vector = self.encode_query(question.strip())

        scores, indices = self.index.search(
            query_vector,
            self.index.ntotal
        )

        results = []

        for score, index in zip(scores[0], indices[0]):
            if index == -1:
                continue

            chunk = self.metadata[int(index)]
            metadata = chunk["metadata"]

            if document_ids and chunk["document_id"] not in document_ids:
                continue

            if languages and metadata.get("language") not in languages:
                continue

            if laws and metadata.get("law") not in laws:
                continue

            if content_types and metadata.get("content_type") not in content_types:
                continue

            if (
                document_status is not None
                and metadata.get("document_status") != document_status
            ):
                continue

            results.append({
                "score": float(score),
                "chunk_id": chunk["chunk_id"],
                "document_id": chunk["document_id"],
                "text": chunk["text"],
                "metadata": metadata
            })

            if len(results) == top_k:
                break

        return results

# ============================================================
# TEST DU MOTEUR
# ============================================================

if __name__ == "__main__":

    engine = LegalSearchEngine()

    question = (
        "Quelles sont les obligations du responsable du traitement "
        "concernant la protection des données personnelles ?"
    )

    results = engine.search(question, top_k=5)

    print("\n========== RÉSULTATS DE RECHERCHE ==========")

    for i, result in enumerate(results, start=1):

        metadata = result["metadata"]

        print(f"\n--- Résultat {i} ---")
        print("Score :", round(result["score"], 4))
        print("Document :", result["document_id"])
        print("Type :", metadata["content_type"])
        print("Article :", metadata.get("article_number"))
        print("Loi :", metadata["law"])
        print("Langue :", metadata["language"])
        print("Pages :", metadata.get("start_page"), "-", metadata.get("end_page"))

        print("\nExtrait :")
        print(result["text"][:700])
