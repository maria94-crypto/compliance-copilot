from pathlib import Path
import os
import threading

from dotenv import load_dotenv
from groq import Groq


PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


class GroqClientManager:
    """
    Gestion centralisee des cles Groq.
    Bascule vers la cle suivante si une cle renvoie HTTP 401.
    """

    def __init__(self, timeout=180):
        self.keys = [
            os.getenv(f"GROQ_API_KEY_{i}")
            for i in range(1, 4)
        ]
        self.keys = [key.strip() for key in self.keys if key and key.strip()]

        if not self.keys:
            raise RuntimeError("Aucune cle Groq configuree dans .env")

        self.timeout = timeout
        self.current_index = 0
        self.invalid_indices = set()
        self.lock = threading.Lock()
        self.clients = {}

    def _get_client(self, index):
        if index not in self.clients:
            self.clients[index] = Groq(
                api_key=self.keys[index],
                timeout=self.timeout,
                max_retries=0,
            )
        return self.clients[index]

    def chat_completion(self, model, messages, **kwargs):
        with self.lock:
            start_index = self.current_index

        attempted = 0
        total = len(self.keys)

        while attempted < total:
            with self.lock:
                index = (start_index + attempted) % total

                if index in self.invalid_indices:
                    attempted += 1
                    continue

            client = self._get_client(index)

            try:
                response = client.chat.completions.create(
                    model=model,
                    messages=messages,
                    **kwargs,
                )

                with self.lock:
                    self.current_index = index

                return response

            except Exception as exc:
                status_code = getattr(exc, "status_code", None)
                print(
    f"[DEBUG GROQ] Cle {index + 1} | "
    f"HTTP {status_code} | "
    f"{type(exc).__name__}: {str(exc)[:300]}"
)

                if status_code == 401:
                    with self.lock:
                        self.invalid_indices.add(index)
                        self.current_index = (index + 1) % total

                    print(
                        f"Cle Groq numero {index + 1} invalide. "
                        "Tentative avec la cle suivante."
                    )
                    attempted += 1
                    continue

                if status_code == 429:
                    print(
                         f"Limite atteinte pour la cle numero {index + 1}. "
                         "Tentative avec la cle suivante."
                     )
                    attempted += 1
                    continue

                raise

        raise RuntimeError(
            "Toutes les cles Groq configurees ont echoue "
            "(erreur d'authentification ou limite de requetes)."
        )


groq_manager = GroqClientManager()