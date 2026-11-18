
from pathlib import Path

import numpy as np
from FlagEmbedding import BGEM3FlagModel

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Filter,
    FieldCondition,
    MatchAny,
)


# ============================================================
# CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

MODEL_NAME = "BAAI/bge-m3"

QDRANT_URL = "http://localhost:6333"
COLLECTION_NAME = "compliance_legal_chunks"

TOP_K = 5
MAX_LENGTH = 2048


# ============================================================
# MOTEUR DE RECHERCHE QDRANT
# ============================================================

class QdrantLegalSearchEngine:

    def __init__(self):

        print("Connexion à Qdrant...")

        self.client = QdrantClient(
            url=QDRANT_URL,
            timeout=60
        )

        if not self.client.collection_exists(COLLECTION_NAME):
            raise ValueError(
                f"La collection '{COLLECTION_NAME}' "
                "n'existe pas dans Qdrant."
            )

        collection_info = self.client.get_collection(
            COLLECTION_NAME
        )

        print(
            "Collection connectée :",
            COLLECTION_NAME
        )

        print(
            "Nombre de points :",
            collection_info.points_count
        )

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
    # CONSTRUCTION DES FILTRES QDRANT
    # --------------------------------------------------------

    def build_filter(
        self,
        document_ids=None,
        languages=None,
        laws=None,
        content_types=None,
        document_status=None
    ):

        conditions = []

        if document_ids:
            conditions.append(
                FieldCondition(
                    key="document_id",
                    match=MatchAny(any=list(document_ids))
                )
            )

        if languages:
            conditions.append(
                FieldCondition(
                    key="language",
                    match=MatchAny(any=list(languages))
                )
            )

        if laws:
            conditions.append(
                FieldCondition(
                    key="law",
                    match=MatchAny(any=list(laws))
                )
            )

        if content_types:
            conditions.append(
                FieldCondition(
                    key="content_type",
                    match=MatchAny(any=list(content_types))
                )
            )

        if document_status is not None:
            conditions.append(
                FieldCondition(
                    key="document_status",
                    match=MatchAny(any=[document_status])
                )
            )

        if not conditions:
            return None

        return Filter(must=conditions)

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

        # Encoder la question avec le même modèle BGE-M3.
        query_vector = self.encode_query(question.strip())

        # Construire les filtres.
        query_filter = self.build_filter(
            document_ids=document_ids,
            languages=languages,
            laws=laws,
            content_types=content_types,
            document_status=document_status
        )

        # Recherche dans Qdrant.
        response = self.client.query_points(
            collection_name=COLLECTION_NAME,
            query=query_vector[0].tolist(),
            query_filter=query_filter,
            limit=top_k,
            with_payload=True
        )

        results = []

        for point in response.points:

            payload = point.payload or {}
            metadata = payload.get("metadata") or {}

            results.append({
                "score": float(point.score),
                "chunk_id": payload["chunk_id"],
                "document_id": payload["document_id"],
                "text": payload["text"],
                "metadata": metadata
            })

        return results

    # --------------------------------------------------------
    # FERMETURE DE LA CONNEXION
    # --------------------------------------------------------

    def close(self):

        self.client.close()


# ============================================================
# TEST DU MOTEUR
# ============================================================

if __name__ == "__main__":

    engine = QdrantLegalSearchEngine()

    try:

        question = (
            "Quelles sont les obligations du responsable du traitement "
            "concernant la protection des données personnelles ?"
        )

        results = engine.search(
            question,
            top_k=5
        )

        print("\n========== RÉSULTATS DE RECHERCHE QDRANT ==========")

        for i, result in enumerate(results, start=1):

            metadata = result["metadata"]

            print(f"\n--- Résultat {i} ---")
            print("Score :", round(result["score"], 4))
            print("Document :", result["document_id"])
            print("Type :", metadata.get("content_type"))
            print("Article :", metadata.get("article_number"))
            print("Loi :", metadata.get("law"))
            print("Langue :", metadata.get("language"))
            print(
                "Pages :",
                metadata.get("start_page"),
                "-",
                metadata.get("end_page")
            )

            print("\nExtrait :")
            print(result["text"][:700])

    finally:
        engine.close()
