
import unittest

from src.generation.response_formatter import ResponseFormatter


class TestResponseFormatter(unittest.TestCase):

    def test_completed_response(self):
        result = ResponseFormatter.format_response(
            question="Que dit la loi ?",
            answer="La collecte doit respecter la finalité [S1].",
            sources=[{"source_id": "S1", "article_number": "10"}],
            status="completed",
            citation_validation={"is_valid": True},
            metrics={"citation_precision": 1.0}
        )

        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["question"], "Que dit la loi ?")
        self.assertTrue(result["citation_validation"]["is_valid"])
        self.assertEqual(result["metrics"]["citation_precision"], 1.0)
        self.assertIsNotNone(result["timestamp"])

    def test_no_context_response(self):
        result = ResponseFormatter.format_response(
            question="Question juridique",
            status="no_context"
        )

        self.assertIsNone(result["answer"])
        self.assertEqual(result["sources"], [])
        self.assertEqual(result["status"], "no_context")

    def test_invalid_status(self):
        with self.assertRaises(ValueError):
            ResponseFormatter.format_response(
                question="Test",
                status="unknown"
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
