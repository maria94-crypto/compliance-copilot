import re

from src.retrieval.hybrid_search import HybridSearchEngine
from src.retrieval.law_filters import normalize_laws


class AdaptiveRetriever:
    """Recherche adaptative dense / BM25 / hybride, avec reranker optionnel.

    Changement v2 (décembre 2026) — justifié par le benchmark de 56 questions :
    une question qui cite « article N » était envoyée vers BM25. Or « article 2 »
    existe dans les 7 documents : en recherche globale, BM25 ne peut pas savoir
    lequel est visé (R@5 adaptive v1 = 0.646 contre 0.807 pour le dense).
    Par défaut, ces questions passent maintenant par le dense
    (`exact_reference_strategy="dense"`). La valeur "bm25" restaure le
    comportement d'origine (v1).
    """

    VALID_STRATEGIES = {"dense", "bm25", "hybrid"}

    def __init__(
        self,
        candidate_k=30,
        rrf_k=60,
        exact_reference_strategy="dense",
        use_reranker=False,
        reranker_model="BAAI/bge-reranker-v2-m3",
        rerank_pool=20,
    ):
        print("Initialisation de l'Adaptive Retriever...")

        if exact_reference_strategy not in self.VALID_STRATEGIES:
            raise ValueError(
                f"exact_reference_strategy doit être parmi {sorted(self.VALID_STRATEGIES)}"
            )

        self.engine = HybridSearchEngine(
            candidate_k=candidate_k,
            rrf_k=rrf_k,
            use_reranker=False
        )

        self.candidate_k = candidate_k
        self.rrf_k = rrf_k
        self.exact_reference_strategy = exact_reference_strategy
        self.rerank_pool = rerank_pool
        self.reranker = None

        if use_reranker:
            from FlagEmbedding import FlagReranker
            print(f"Chargement du reranker {reranker_model}...")
            try:
                self.reranker = FlagReranker(reranker_model, use_fp16=False, devices="cpu")
            except TypeError:  # anciennes versions de FlagEmbedding
                self.reranker = FlagReranker(reranker_model, use_fp16=False)

        print("Adaptive Retriever prêt.")

    def _has_exact_reference(self, question):
        pattern = r"\b(?:article|art\.?)\s*\d+[a-z]?\b"
        return bool(re.search(pattern, question, re.IGNORECASE))

    def _fuse_results(self, dense_results, bm25_results):
        fused = {}

        for rank, result in enumerate(dense_results, start=1):
            chunk_id = result["chunk_id"]
            if chunk_id not in fused:
                fused[chunk_id] = {**result, "rrf_score": 0.0, "dense_rank": None, "bm25_rank": None}
            fused[chunk_id]["rrf_score"] += 1 / (self.rrf_k + rank)
            fused[chunk_id]["dense_rank"] = rank

        for rank, result in enumerate(bm25_results, start=1):
            chunk_id = result["chunk_id"]
            if chunk_id not in fused:
                fused[chunk_id] = {**result, "rrf_score": 0.0, "dense_rank": None, "bm25_rank": None}
            fused[chunk_id]["rrf_score"] += 1 / (self.rrf_k + rank)
            fused[chunk_id]["bm25_rank"] = rank

        return sorted(fused.values(), key=lambda item: item["rrf_score"], reverse=True)

    def _select_strategy(self, question, dense_results, bm25_results):
        # Référence d'article : stratégie configurable (dense par défaut, voir docstring).
        if self._has_exact_reference(question):
            return self.exact_reference_strategy

        dense_top = {item["chunk_id"] for item in dense_results[:5]}
        bm25_top = {item["chunk_id"] for item in bm25_results[:5]}

        # Accord entre les deux méthodes : la fusion est pertinente.
        if len(dense_top.intersection(bm25_top)) >= 2:
            return "hybrid"

        # Sinon, priorité à la recherche sémantique.
        return "dense"

    def _rerank(self, question, results):
        pool = results[:self.rerank_pool]
        if not pool or self.reranker is None:
            return results
        scores = self.reranker.compute_score(
            [[question, item["text"]] for item in pool],
            normalize=True, max_length=512, batch_size=8,
        )
        if not isinstance(scores, list):
            scores = [scores]
        ranked = []
        for score, item in sorted(zip(scores, pool), key=lambda x: x[0], reverse=True):
            ranked.append({**item, "rerank_score": float(score)})
        return ranked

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
        strategy = self._select_strategy(question, dense_results, bm25_results)

        # 4. Results according to the selected strategy
        if strategy == "dense":
            results = dense_results
        elif strategy == "bm25":
            results = bm25_results
        else:
            results = self._fuse_results(dense_results, bm25_results)

        # 5. Optional reranking
        if self.reranker is not None:
            results = self._rerank(question, results)

        # 6. Keep the selected strategy visible for evaluation
        final_results = []
        for result in results[:top_k]:
            item = dict(result)
            item["adaptive_strategy"] = strategy + ("+rerank" if self.reranker is not None else "")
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
