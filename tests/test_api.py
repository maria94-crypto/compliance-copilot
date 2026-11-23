
import unittest
from fastapi.testclient import TestClient

from src.api import main


class FakePipeline:
    def answer(
    self,
    question,
    document_ids=None,
    languages=None,
    laws=None
):
        return {
            "question": question,
            "answer": "Réponse de test. [S1]",
            "sources": [
                {
                    "source_id": "S1",
                    "document_id": "TN_2004_63_FR",
                    "article_number": "5",
                    "text": "Texte juridique de test."
                }
            ],
            "status": "completed",
            "citation_validation": {"is_valid": True},
            "received_laws": laws
        }


class TestComplianceAPI(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(main.app)

    def test_root_endpoint(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["docs"], "/docs")

    def test_health_endpoint(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

    def test_ask_endpoint(self):
        original_pipeline = main.pipeline
        try:
            main.pipeline = FakePipeline()

            response = self.client.post(
                "/ask",
                json={
                    "question": "Que dit la loi tunisienne ?",
                    "languages": ["fr"],
                    "document_ids": ["TN_2004_63_FR"],
                     "laws": ["TN_2004_63"]
                }
            )

            self.assertEqual(response.status_code, 200)
            data = response.json()
            self.assertEqual(data["status"], "completed")
            self.assertTrue(data["citation_validation"]["is_valid"])
            self.assertEqual(data["received_laws"], ["TN_2004_63"])
        finally:
            main.pipeline = original_pipeline

    def test_ask_rejects_invalid_question(self):
        response = self.client.post("/ask", json={"question": " "})
        self.assertIn(response.status_code, (400, 422))

    def test_ask_rejects_missing_question(self):
        response = self.client.post("/ask", json={})
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
