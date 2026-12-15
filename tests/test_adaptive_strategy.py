"""Teste la règle de sélection de l'AdaptiveRetriever sans charger Qdrant ni BGE-M3."""

import pytest

from src.retrieval.adaptive_retriever import AdaptiveRetriever


def make(exact="dense"):
    r = AdaptiveRetriever.__new__(AdaptiveRetriever)  # pas d'__init__ : aucun modèle chargé
    r.exact_reference_strategy = exact
    r.rrf_k = 60
    r.reranker = None
    return r


def res(*ids):
    return [{"chunk_id": i, "text": i} for i in ids]


def test_article_reference_goes_to_dense_by_default():
    r = make()
    assert r._select_strategy("Que dit l'article 2 ?", res("a", "b"), res("c", "d")) == "dense"


def test_v1_behaviour_still_available():
    r = make(exact="bm25")
    assert r._select_strategy("Que dit l'article 2 ?", res("a"), res("b")) == "bm25"


def test_overlap_gives_hybrid():
    r = make()
    assert r._select_strategy("consentement", res("a", "b", "c"), res("a", "b", "x")) == "hybrid"


def test_no_overlap_gives_dense():
    r = make()
    assert r._select_strategy("consentement", res("a", "b"), res("x", "y")) == "dense"


def test_invalid_strategy_rejected():
    with pytest.raises(ValueError):
        AdaptiveRetriever(exact_reference_strategy="magic")


def test_rerank_orders_by_score():
    r = make()

    class FakeReranker:
        def compute_score(self, pairs, **kw):
            return [0.1, 0.9, 0.5]

    r.reranker, r.rerank_pool = FakeReranker(), 20
    out = r._rerank("q", res("a", "b", "c"))
    assert [x["chunk_id"] for x in out] == ["b", "c", "a"]
