import unittest
from unittest.mock import patch, MagicMock

import httpx

from src.generation.ollama_generator import OllamaGenerator


class TestOllamaGenerator(unittest.TestCase):

    def setUp(self):
        self.generator = OllamaGenerator()
        self.question = "Comment protéger les données personnelles ?"
        self.context = "[S1]\nArticle: 18\nTexte juridique: Assurer la sécurité des données."
        self.sources = [
            {
                "source_id": "S1",
                "document_id": "TN_2004_63_FR",
                "article_number": "18"
            }
        ]

    @patch("src.generation.ollama_generator.httpx.post")
    def test_generate_success(self, mock_post):
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "response": "Les données doivent être protégées [S1]."
        }
        mock_post.return_value = mock_response

        answer = self.generator.generate(
            self.question, self.context, self.sources
        )

        self.assertEqual(answer, "Les données doivent être protégées [S1].")
        mock_post.assert_called_once()

        call_args = mock_post.call_args
        self.assertIn("/api/generate", call_args.args[0])

        payload = call_args.kwargs["json"]
        self.assertEqual(payload["model"], "qwen2.5:7b")
        self.assertFalse(payload["stream"])
        self.assertIn(self.question, payload["prompt"])
        self.assertIn("[S1]", payload["prompt"])

    @patch("src.generation.ollama_generator.httpx.post")
    def test_empty_response_raises_error(self, mock_post):
        mock_response = MagicMock()
        mock_response.json.return_value = {"response": ""}
        mock_post.return_value = mock_response

        with self.assertRaisesRegex(RuntimeError, "réponse vide"):
            self.generator.generate(
                self.question, self.context, self.sources
            )

    @patch("src.generation.ollama_generator.httpx.post")
    def test_timeout_raises_error(self, mock_post):
        mock_post.side_effect = httpx.TimeoutException("Timeout")

        with self.assertRaisesRegex(RuntimeError, "dépassé le délai"):
            self.generator.generate(
                self.question, self.context, self.sources
            )

    @patch("src.generation.ollama_generator.httpx.post")
    def test_connection_error_raises_error(self, mock_post):
        mock_post.side_effect = httpx.ConnectError("Connection refused")

        with self.assertRaisesRegex(RuntimeError, "Impossible de contacter Ollama"):
            self.generator.generate(
                self.question, self.context, self.sources
            )

    @patch("src.generation.ollama_generator.httpx.post")
    def test_empty_question_is_rejected(self, mock_post):
        with self.assertRaises(ValueError):
            self.generator.generate(
                "", self.context, self.sources
            )

        mock_post.assert_not_called()

    @patch("src.generation.ollama_generator.httpx.post")
    def test_empty_context_is_rejected(self, mock_post):
        with self.assertRaises(ValueError):
            self.generator.generate(
                self.question, "", self.sources
            )

        mock_post.assert_not_called()


if __name__ == "__main__":
    unittest.main()
