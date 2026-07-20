"""
Service d'appel au LLM via Ollama (ex: llama3.1), avec support du streaming.
"""
from collections.abc import AsyncIterator

import httpx
import json
from loguru import logger

from app.core.config import get_settings

settings = get_settings()

SYSTEM_PROMPT = """Tu es un assistant qui répond aux questions en te basant UNIQUEMENT sur le contexte fourni,
extrait de documents d'entreprise. Règles strictes :
- Si la réponse ne se trouve pas dans le contexte, dis clairement que tu ne sais pas — n'invente jamais.
- Cite les sources pertinentes (nom du document, page) quand c'est possible.
- Sois concis et direct.
"""


def build_prompt(question: str, context_chunks: list[str]) -> str:
    """Construit le prompt final envoyé au LLM à partir de la question et des chunks récupérés."""
    context = "\n\n---\n\n".join(context_chunks) if context_chunks else "(aucun contexte trouvé)"
    return f"""Contexte extrait des documents :

{context}

---

Question : {question}

Réponse :"""


class LLMService:
    def __init__(self) -> None:
        self.base_url = settings.OLLAMA_BASE_URL
        self.model = settings.OLLAMA_LLM_MODEL

    async def generate(self, question: str, context_chunks: list[str]) -> str:
        """Génère une réponse complète (non streamée) — utile pour la mise en cache Redis."""
        prompt = build_prompt(question, context_chunks)
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{self.base_url}/api/chat",
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": prompt},
                    ],
                    "stream": False,
                },
            )
            response.raise_for_status()
            return response.json()["message"]["content"]

    async def generate_stream(self, question: str, context_chunks: list[str]) -> AsyncIterator[str]:
        """Génère la réponse en streaming (token par token) pour un affichage progressif côté client."""
        prompt = build_prompt(question, context_chunks)
        async with httpx.AsyncClient(timeout=120.0) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/api/chat",
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": prompt},
                    ],
                    "stream": True,
                },
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line:
                        continue
                    chunk = json.loads(line)
                    content = chunk.get("message", {}).get("content", "")
                    if content:
                        yield content
                    if chunk.get("done"):
                        break


llm_service = LLMService()
