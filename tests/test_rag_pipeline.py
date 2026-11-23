
import unittest

from src.generation.rag_pipeline import RAGPipeline


class FakeRetriever:
    def search(self, question, **kwargs):
        return [{"chunk_id": "chunk_001", "text": "Texte juridique de test"}]


class FakeContextBuilder:
    def __init__(self, sources=None):
        self.sources = sources or []

    def build_context(self, retrieval_results):
        return {
            "context": "Texte juridique de test.",
            "sources": self.sources,
            "token_count": 100,
            "chunks_used": len(self.sources),
            "chunks_skipped": 0
        }


class FakeGenerator:
    def generate(self, question, context, sources):
        return "Les finalités de la collecte doivent être déterminées [S1]."


class TestRAGPipeline(unittest.TestCase):

    def setUp(self):
        self.sources = [{
            "source_id": "S1",
            "document_id": "TN_2004_63_FR",
            "article_number": "10",
            "text": "Les finalités de la collecte doivent être déterminées."
        }]

    def test_successful_generation(self):
        pipeline = RAGPipeline(
            retriever=FakeRetriever(),
            context_builder=FakeContextBuilder(self.sources),
            generator=FakeGenerator()
        )

        result = pipeline.answer("Quelles sont les finalités de la collecte ?")

        self.assertEqual(result["status"], "completed")
        self.assertTrue(result["answer"])
        self.assertTrue(result["sources"])
        self.assertIn("citation_validation", result)
        self.assertTrue(result["citation_validation"]["is_valid"])

    def test_pipeline_without_generator(self):
        pipeline = RAGPipeline(
            retriever=FakeRetriever(),
            context_builder=FakeContextBuilder(self.sources),
            generator=None
        )

        result = pipeline.answer("Quelles sont les finalités de la collecte ?")

        self.assertEqual(result["status"], "awaiting_generator")
        self.assertTrue(result["sources"])
        self.assertIn("context", result)

    def test_pipeline_without_context(self):
        pipeline = RAGPipeline(
            retriever=FakeRetriever(),
            context_builder=FakeContextBuilder([]),
            generator=FakeGenerator()
        )

        result = pipeline.answer("Question sans contexte")

        self.assertEqual(result["status"], "no_context")


if __name__ == "__main__":
    unittest.main(verbosity=2)
