import re

from src.retrieval.hybrid_search import HybridSearchEngine

from src.retrieval.law_filters import normalize_laws
class AdaptiveRetriever:

    def __init__(self, candidate_k=30, rrf_k=60):
        print("Initialisation de l'Adaptive Retriever...")

        self.engine = HybridSearchEngine(
            candidate_k=candidate_k,
            rrf_k=rrf_k,
            use_reranker=False
        )

        self.candidate_k = candidate_k
        self.rrf_k = rrf_k

        print("Adaptive Retriever prêt.")

    def _has_exact_reference(self, question):
        pattern = r"\b(?:article|art\.?)\s*\d+[a-z]?\b"
        return bool(re.search(pattern, question, re.IGNORECASE))

    def _fuse_results(self, dense_results, bm25_results):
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

        return sorted(
            fused.values(),
            key=lambda item: item["rrf_score"],
            reverse=True
        )

    def _select_strategy(self, question, dense_results, bm25_results):
        # Exact legal references favor lexical retrieval.
        if self._has_exact_reference(question):
            return "bm25"

        dense_top = {
            item["chunk_id"]
            for item in dense_results[:5]
        }

        bm25_top = {
            item["chunk_id"]
            for item in bm25_results[:5]
        }

        overlap = len(dense_top.intersection(bm25_top))

        # Agreement between both methods supports fusion.
        if overlap >= 2:
            return "hybrid"

        # Otherwise, prioritize semantic retrieval.
        return "dense"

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
        if not isinstance(question, str) or not question.strip():
            raise ValueError("La question ne peut pas être vide.")

        if top_k < 1:
            raise ValueError("top_k doit être supérieur ou égal à 1.")
        laws = normalize_laws(laws)
        # 1. Dense retrieval
        dense_results = self.engine.dense_engine.search(
            question,
            top_k=self.candidate_k,
            document_ids=document_ids,
            languages=languages,
            laws=laws,
            content_types=content_types,
            document_status=document_status
        )

        # 2. BM25 retrieval
        bm25_results = self.engine._bm25_search(
            question,
            document_ids=document_ids,
            languages=languages,
            laws=laws,
            content_types=content_types,
            document_status=document_status
        )

        # 3. Adaptive strategy selection
        strategy = self._select_strategy(
            question,
            dense_results,
            bm25_results
        )

        # 4. Return results according to selected strategy
        if strategy == "dense":
            results = dense_results

        elif strategy == "bm25":
            results = bm25_results

        else:
            results = self._fuse_results(
                dense_results,
                bm25_results
            )

        # 5. Keep the selected strategy visible for evaluation
        final_results = []

        for result in results[:top_k]:
            item = dict(result)
            item["adaptive_strategy"] = strategy
            final_results.append(item)

        return final_results
    def multi_law_search(
        self,
        question,
        laws,
        top_k=5,
        per_law_k=None,
        document_ids=None,
        languages=None,
        languages_by_law=None,
        content_types=None,
        document_status=None,
        document_status_by_law=None,
    ):
        from src.retrieval.law_filters import normalize_laws
        laws = normalize_laws(laws)
        return self.engine.dense_engine.multi_law_search(
            question=question,
            laws=laws,
            top_k=top_k,
            per_law_k=per_law_k,
            document_ids=document_ids,
            languages=languages,
            languages_by_law=languages_by_law,
            content_types=content_types,
            document_status=document_status,
            document_status_by_law=document_status_by_law,
        )
