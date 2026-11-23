
import httpx


class OllamaGenerator:
    """
    Générateur de réponses juridiques utilisant un modèle Ollama local.
    """

    def __init__(
        self,
        model="qwen2.5:3b",
        base_url="http://localhost:11434",
        timeout=180,
        temperature=0.1,
        num_predict=600
    ):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.temperature = temperature
        self.num_predict = num_predict

    def generate(self, question, context, sources):

        if not isinstance(question, str) or not question.strip():
            raise ValueError("La question ne peut pas être vide.")

        if not isinstance(context, str) or not context.strip():
            raise ValueError("Le contexte juridique est vide.")

        if not isinstance(sources, list) or not sources:
            raise ValueError("Aucune source juridique disponible.")

        source_references = []

        for source in sources:
            source_id = source.get("source_id", "Inconnu")
            document_id = source.get("document_id", "Inconnu")
            article = source.get("article_number", "Non précisé")

            source_references.append(
                f"- {source_id}: {document_id}, article {article}"
            )

        system_prompt = """
Tu es Compliance Copilot, un assistant spécialisé en droit de la
protection des données personnelles et en réglementation de
l'intelligence artificielle.

RÈGLES OBLIGATOIRES :

1. Réponds dans la même langue que la question : français, anglais
   ou arabe.

2. Utilise exclusivement les informations présentes dans le
   CONTEXTE JURIDIQUE.

3. N'invente jamais une loi, un article, une obligation ou une sanction.

4. Chaque affirmation juridique doit être suivie immédiatement
   de la citation de la source qui contient réellement
   cette information.

   Ne cite jamais une source uniquement parce qu'elle traite
   du même sujet ou de la même loi.

   Si plusieurs sources contiennent des informations différentes,
   utilise la source correspondant précisément à chaque affirmation.

   Une obligation générale et les mesures détaillées qui en découlent
   doivent être citées séparément si elles proviennent d'articles
   différents.

5. FORMAT DE CITATION STRICTEMENT OBLIGATOIRE :
   Utilise uniquement les formats [S1], [S2], [S3], etc.
   Place la citation à la fin de la phrase qui contient
   l'affirmation juridique.

6. INTERDICTIONS :
   - Ne jamais écrire "S1:" ou "S2:".
   - Ne jamais écrire "**S1**" ou "Source S1".
   - Ne jamais citer un identifiant sans crochets.
   - Ne jamais inventer un identifiant de source.
   - Ne jamais confondre un identifiant de source avec
     un numéro d'article juridique.

7. Utilise uniquement les identifiants présents dans
   les SOURCES DISPONIBLES.

8. Si une source mentionne explicitement un autre article,
   tu peux signaler cette référence croisée, mais ne prétends
   pas avoir consulté le texte complet de cet autre article.

9. Ne présente jamais une interprétation comme une obligation
   explicitement écrite dans la loi.

10. Si les sources ne permettent pas de répondre complètement,
    indique clairement les informations manquantes.

11. Si plusieurs réglementations sont présentes, distingue-les
    clairement.

12. Privilégie une réponse concise, structurée et précise.
    Évite les répétitions et les longues reproductions du texte.

EXEMPLE DE FORMAT ATTENDU :

Le responsable du traitement doit prendre les précautions
nécessaires pour protéger les données personnelles. [S1]

Les mesures techniques doivent notamment empêcher les accès
et les modifications non autorisés. [S5]

Cet exemple illustre uniquement le format des citations.
Le contenu de la réponse doit toujours provenir du contexte fourni.
"""

        prompt = f"""
QUESTION DE L'UTILISATEUR :
{question}

SOURCES DISPONIBLES :
{chr(10).join(source_references)}

CONTEXTE JURIDIQUE :
{context}

CONSIGNE :
Réponds directement à la question en respectant toutes les règles.

Pour chaque affirmation juridique, ajoute une citation au format
[S1], [S2], etc. immédiatement à la fin de la phrase.

Vérifie avant de terminer :
- Chaque citation possède des crochets.
- Chaque identifiant correspond à une source disponible.
- Aucune affirmation juridique importante n'est sans citation.
- Aucun identifiant de source n'est présenté comme un numéro d'article.

Produis uniquement la réponse destinée à l'utilisateur.

IMPORTANT :
Avant de rédiger, associe chaque information juridique à l'article
correspondant dans les SOURCES DISPONIBLES.

Ne réutilise pas systématiquement la première source.
Chaque mesure détaillée doit être attribuée à la source qui
contient effectivement cette mesure.
"""

        payload = {
            "model": self.model,
            "system": system_prompt,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": self.temperature,
                "num_predict": self.num_predict
            }
        }

        try:
            response = httpx.post(
                f"{self.base_url}/api/generate",
                json=payload,
                timeout=self.timeout
            )

            response.raise_for_status()

        except httpx.TimeoutException as exc:
            raise RuntimeError(
                "Le modèle Ollama a dépassé le délai autorisé."
            ) from exc

        except httpx.HTTPStatusError as exc:
            raise RuntimeError(
                f"Erreur Ollama HTTP : {exc.response.status_code}"
            ) from exc

        except httpx.RequestError as exc:
            raise RuntimeError(
                "Impossible de contacter Ollama. "
                "Vérifiez que le service est démarré."
            ) from exc

        data = response.json()
        answer = data.get("response", "").strip()

        if not answer:
            raise RuntimeError(
                "Ollama a retourné une réponse vide."
            )

        return answer
