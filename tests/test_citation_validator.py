
import unittest

from src.generation.citation_validator import CitationValidator


class TestCitationValidator(unittest.TestCase):

    def setUp(self):
        self.validator = CitationValidator()

    def test_valid_cross_reference(self):
        sources = [
            {
                "source_id": "S5",
                "article_number": "19",
                "text": (
                    "Art. 19. Les précautions prévues "
                    "à l'article 18 de la présente loi doivent :"
                )
            }
        ]

        answer = (
            "Les précautions prévues à l'article 18 "
            "sont détaillées dans l'article 19 [S5]."
        )

        result = self.validator.validate(answer, sources)

        self.assertTrue(result["is_valid"])
        self.assertEqual(len(result["article_mismatches"]), 0)

        statuses = [
            ref["status"] for ref in result["article_references"]
        ]

        self.assertIn("cross_reference", statuses)
        self.assertIn("verified", statuses)

    def test_valid_cross_reference_article_22(self):
        sources = [
            {
                "source_id": "S4",
                "article_number": "8",
                "text": (
                    "Art. 8. La déclaration que les conditions "
                    "prévues par l'article 22 sont réunies."
                )
            }
        ]

        answer = (
            "L'article 8 exige de déclarer que les conditions "
            "de l'article 22 sont réunies [S4]."
        )

        result = self.validator.validate(answer, sources)

        self.assertTrue(result["is_valid"])
        self.assertEqual(len(result["article_mismatches"]), 0)

    def test_real_article_mismatch(self):
        sources = [
            {
                "source_id": "S1",
                "article_number": "18",
                "text": "Art. 18. Assurer la sécurité des données."
            }
        ]

        answer = "L'article 25 impose cette obligation [S1]."

        result = self.validator.validate(answer, sources)

        self.assertFalse(result["is_valid"])
        self.assertEqual(len(result["article_mismatches"]), 1)
        self.assertEqual(
            result["article_mismatches"][0]["status"],
            "mismatch"
        )

    def test_invalid_citation(self):
        sources = [
            {
                "source_id": "S1",
                "article_number": "18",
                "text": "Art. 18. Sécurité des données."
            }
        ]

        answer = "Cette obligation est prévue [S9]."

        result = self.validator.validate(answer, sources)

        self.assertFalse(result["is_valid"])
        self.assertIn("S9", result["invalid_citations"])

    
    def test_wrong_source_for_specific_security_measures(self):
        sources = [
            {
                "source_id": "S1",
                "article_number": "18",
                "text": (
                    "Art. 18. Le responsable du traitement "
                    "doit assurer la sécurité des données personnelles."
                )
            },
            {
                "source_id": "S5",
                "article_number": "19",
                "text": (
                    "Art. 19. Les précautions doivent empêcher "
                    "tout accès non autorisé aux données "
                    "et leur divulgation."
                )
            }
        ]

        answer = (
            "Le responsable doit empêcher tout accès non "
            "autorisé aux données et leur divulgation [S1]."
        )

        result = self.validator.validate(answer, sources)

        self.assertTrue(result["is_valid"])
        self.assertGreater(len(result["unsupported_claims"]), 0)
        self.assertIn(
            result["unsupported_claims"][0]["status"],
            ["partial_support", "low_lexical_support"]
        )