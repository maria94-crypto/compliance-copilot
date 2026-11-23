
import unittest
from collections import Counter

from src.retrieval.hybrid_search import HybridSearchEngine
from src.retrieval.law_filters import normalize_laws


class TestLawFilters(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.engine = HybridSearchEngine(
            candidate_k=30,
            use_reranker=False
        )

    @classmethod
    def tearDownClass(cls):
        cls.engine.dense_engine.close()

    def test_bm25_tunisian_law(self):
        results = self.engine._bm25_search(
            "protection des données personnelles",
            laws=normalize_laws(["TN_2004_63"])
        )

        self.assertGreater(len(results), 0)

        for result in results:
            self.assertEqual(
                result["metadata"]["law"],
                "Loi organique 2004-63"
            )

    def test_bm25_gdpr(self):
        results = self.engine._bm25_search(
            "personal data protection",
            laws=normalize_laws(["GDPR"])
        )

        self.assertGreater(len(results), 0)

        for result in results:
            self.assertEqual(result["metadata"]["law"], "GDPR")

    def test_bm25_ai_act(self):
        results = self.engine._bm25_search(
            "artificial intelligence risk",
            laws=normalize_laws(["EU_AI_ACT"])
        )

        self.assertGreater(len(results), 0)

        for result in results:
            self.assertEqual(result["metadata"]["law"], "AI_ACT")

    def test_qdrant_law_filters(self):
        cases = [
            ("TN_2004_63", "Loi organique 2004-63"),
            ("GDPR", "GDPR"),
            ("EU_AI_ACT", "AI_ACT")
        ]

        for public_id, expected_law in cases:
            with self.subTest(law=public_id):
                results = self.engine.dense_engine.search(
                    "protection des données personnelles",
                    top_k=5,
                    laws=normalize_laws([public_id])
                )

                self.assertGreater(len(results), 0)

                for result in results:
                    self.assertEqual(
                        result["metadata"]["law"],
                        expected_law
                    )


if __name__ == "__main__":
    unittest.main()
