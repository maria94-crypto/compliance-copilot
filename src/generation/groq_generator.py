from src.generation.groq_client import groq_manager


class GroqGenerator:
    """Generation juridique via Groq pour le benchmark."""

    def __init__(
        self,
        model="openai/gpt-oss-20b",
        temperature=0.1,
        max_tokens=1200
    ):
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens

    def generate(self, question, context, sources):
        if not question or not question.strip():
            raise ValueError("La question ne peut pas etre vide.")

        if not context or not context.strip():
            raise ValueError("Le contexte juridique est vide.")

        if not isinstance(sources, list) or not sources:
            raise ValueError("Aucune source juridique disponible.")

        source_references = []
        for source in sources:
            source_references.append(
                "- {}: {}, article {}".format(
                    source.get("source_id", "Inconnu"),
                    source.get("document_id", "Inconnu"),
                    source.get("article_number", "Non precise")
                )
            )

        system_prompt = """
Tu es Compliance Copilot, un assistant specialise en droit de la
protection des donnees personnelles et en reglementation de l'IA.

REGLES OBLIGATOIRES :
1. Reponds dans la meme langue que la question : francais, anglais ou arabe.
2. Utilise exclusivement les informations du CONTEXTE JURIDIQUE.
3. N'invente jamais une loi, un article, une obligation ou une sanction.
4. Chaque affirmation juridique doit etre suivie de sa citation.
5. Utilise uniquement les formats [S1], [S2], [S3], etc.
6. Chaque identifiant doit exister dans les SOURCES DISPONIBLES.
7. Ne confonds jamais un identifiant de source avec un numero d'article.
8. Ne presente jamais une interpretation comme une obligation explicite.
9. Si les sources sont insuffisantes, indique les informations manquantes.
10. Distingue clairement les differentes reglementations.
11. Produis une reponse concise, structuree et precise.
12. Produis uniquement la reponse destinee a l'utilisateur.
"""

        prompt = f"""
QUESTION :
{question}

SOURCES DISPONIBLES :
{chr(10).join(source_references)}

CONTEXTE JURIDIQUE :
{context}

Reponds directement en respectant toutes les regles.
Associe chaque affirmation a la source qui la justifie.
"""

        response = groq_manager.chat_completion(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            temperature=self.temperature,
            max_completion_tokens=self.max_tokens
        )

        answer = response.choices[0].message.content

        if not answer or not answer.strip():
            raise RuntimeError("Groq a retourne une reponse vide.")

        return answer.strip()
