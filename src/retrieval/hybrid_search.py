
import json
import re
import unicodedata
from pathlib import Path

from rank_bm25 import BM25Okapi
from FlagEmbedding import FlagReranker

from src.retrieval.search_engine import QdrantLegalSearchEngine

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MAPPING_PATH = PROJECT_ROOT / "data" / "vector_store" / "legal_chunks_mapping.json"


def tokenize(text):
    """
    Tokenisation simple pour les recherches multilingues.
    Préserve les mots, les numéros d'articles et les termes juridiques.
    """
    text = unicodedata.normalize("NFKC", text).casefold()

    # Normalisation arabe pour la recherche uniquement
    text = re.sub(r"[\u064B-\u065F\u0670]", "", text)
    text = text.replace("ـ", "")
    text = re.sub(r"[إأآٱ]", "ا", text)

    return re.findall(r"\w+", text, flags=re.UNICODE)


class HybridSearchEngine:

    def __init__(
        self,
        candidate_k=30,
        rrf_k=60,
        use_reranker=False,
        reranker_model="BAAI/bge-reranker-v2-m3",
        reranker_batch_size=8,
        reranker_max_length=512
    ):
        print("Initialisation de la recherche hybride...")

        # Moteur dense existant
        self.dense_engine = QdrantLegalSearchEngine()
        # Chargement des chunks pour BM25
        with open(MAPPING_PATH, "r", encoding="utf-8") as file:
            self.chunks = json.load(file)

        if not isinstance(self.chunks, list):
            raise ValueError(
                "Le fichier de mapping doit contenir une liste de chunks."
            )

        self.tokenized_corpus = [
            tokenize(chunk["text"])
            for chunk in self.chunks
        ]

        self.bm25 = BM25Okapi(self.tokenized_corpus)

        self.candidate_k = candidate_k
        self.rrf_k = rrf_k

        # Configuration du reranker
        self.use_reranker = use_reranker
        self.reranker = None

        if self.use_reranker:
            print("Chargement du BGE Reranker...")

            self.reranker = FlagReranker(
                reranker_model,
                use_fp16=False,
                devices="cpu",
                batch_size=reranker_batch_size,
                max_length=reranker_max_length
            )

            print("BGE Reranker chargé avec succès.")

        print(f"Index BM25 chargé : {len(self.chunks)} chunks")
        print("Recherche hybride prête.")

    @staticmethod
    def _matches_filters(
        chunk,
        document_ids=None,
        languages=None,
        laws=None,
        content_types=None,
        document_status=None
    ):
        metadata = chunk.get("metadata", {})

        document_id = chunk.get(
            "document_id",
            metadata.get("document_id")
        )
        language = metadata.get("language")
        law = metadata.get("law")
        content_type = metadata.get("content_type")
        status = metadata.get("document_status")

        if document_ids and document_id not in document_ids:
            return False

        if languages and language not in languages:
            return False

        if laws and law not in laws:
            return False

        if content_types and content_type not in content_types:
            return False

        if document_status is not None and status != document_status:
            return False

        return True

    def _bm25_search(
        self,
        question,
        document_ids=None,
        languages=None,
        laws=None,
        content_types=None,
        document_status=None
    ):
        query_tokens = tokenize(question)
        scores = self.bm25.get_scores(query_tokens)

        ranked_indices = sorted(
            range(len(scores)),
            key=lambda i: scores[i],
            reverse=True
        )

        results = []

        for index in ranked_indices:
            chunk = self.chunks[index]

            if not self._matches_filters(
                chunk,
                document_ids=document_ids,
                languages=languages,
                laws=laws,
                content_types=content_types,
                document_status=document_status
            ):
                continue

            if scores[index] <= 0:
                continue

            results.append({
                "chunk_id": chunk["chunk_id"],
                "document_id": chunk.get(
                    "document_id",
                    chunk.get("metadata", {}).get("document_id")
                ),
                "text": chunk["text"],
                "metadata": chunk.get("metadata", {}),
                "bm25_score": float(scores[index])
            })

            if len(results) >= self.candidate_k:
                break

        return results

    def _rerank(self, question, results):
        """
        Réordonne les chunks fusionnés par RRF
        selon leur pertinence par rapport à la question.
        """
        if not results:
            return results

        if self.reranker is None:
            raise RuntimeError(
                "Le reranker n'est pas initialisé. "
                "Active use_reranker=True."
            )

        sentence_pairs = [
            [question, result["text"]]
            for result in results
        ]

        scores = self.reranker.compute_score(
            sentence_pairs,
            normalize=True
        )

        # Gestion du cas où le modèle retourne un seul score
        try:
            scores = list(scores)
        except TypeError:
            scores = [scores]

        if len(scores) != len(results):
            raise ValueError(
                "Le nombre de scores du reranker ne correspond "
                "pas au nombre de chunks."
            )

        for result, score in zip(results, scores):
            result["reranker_score"] = float(score)

        reranked_results = sorted(
            results,
            key=lambda item: item["reranker_score"],
            reverse=True
        )

        return reranked_results

    def search(
        self,
        question,
        top_k=5,
        document_ids=None,
        languages=None,
        laws=None,
        content_types=None,
        document_status=None
    ):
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

        # 1. Recherche dense
        dense_results = self.dense_engine.search(
            question,
            top_k=self.candidate_k,
            document_ids=document_ids,
            languages=languages,
            laws=laws,
            content_types=content_types,
            document_status=document_status
        )

        # 2. Recherche lexicale BM25
        bm25_results = self._bm25_search(
            question,
            document_ids=document_ids,
            languages=languages,
            laws=laws,
            content_types=content_types,
            document_status=document_status
        )

        # 3. Fusion RRF
        fused = {}

        for rank, result in enumerate(dense_results, start=1):
            chunk_id = result["chunk_id"]

            if chunk_id not in fused:
                fused[chunk_id] = {
                    **result,
                    "rrf_score": 0.0,
                    "dense_rank": None,
                    "bm25_rank": None
                }

            fused[chunk_id]["rrf_score"] += (
                1 / (self.rrf_k + rank)
            )
            fused[chunk_id]["dense_rank"] = rank

        for rank, result in enumerate(bm25_results, start=1):
            chunk_id = result["chunk_id"]

            if chunk_id not in fused:
                fused[chunk_id] = {
                    **result,
                    "rrf_score": 0.0,
                    "dense_rank": None,
                    "bm25_rank": None
                }

            fused[chunk_id]["rrf_score"] += (
                1 / (self.rrf_k + rank)
            )
            fused[chunk_id]["bm25_rank"] = rank

        # 4. Classement initial selon RRF
        final_results = sorted(
            fused.values(),
            key=lambda item: item["rrf_score"],
            reverse=True
        )

        # 5. Réordonnancement avec BGE Reranker
        if self.use_reranker:
            final_results = self._rerank(
                question,
                final_results
            )

        # 6. Sélection des meilleurs résultats
        return final_results[:top_k]
    def multi_law_search(
        self,
        question,
        laws,
        top_k=5,
        per_law_k=None,
        document_ids=None,
        languages=None,
        content_types=None,
        document_status=None,
    ):
        """
        Version multi-juridiction du HybridSearchEngine.
        Délègue au dense_engine (meilleure méthode selon le benchmark §6.4)
        pour éviter que la fusion RRF n'aggrave le déséquilibre.
        """
        return self.dense_engine.multi_law_search(
            question=question,
            laws=laws,
            top_k=top_k,
            per_law_k=per_law_k,
            document_ids=document_ids,
            languages=languages,
            content_types=content_types,
            document_status=document_status,
        )
    

