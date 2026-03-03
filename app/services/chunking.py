from pathlib import Path
from typing import Optional

import yaml

from app.llm.base import LLMProvider, ChunkResult
from app.llm.deepseek import get_llm_provider


class ChunkingService:
    def __init__(self, provider: Optional[LLMProvider] = None):
        self._provider = provider or get_llm_provider()
        self._prompts = self._load_prompts()

    def _load_prompts(self) -> dict:
        prompts_path = Path("config/prompts.yaml")
        if prompts_path.exists():
            with open(prompts_path) as f:
                return yaml.safe_load(f) or {}
        return {}

    async def chunk_answer(
        self,
        answer: str,
        question: str,
    ) -> list[ChunkResult]:
        chunking_config = self._prompts.get("chunking", {})
        system = chunking_config.get("system", "")
        user_template = chunking_config.get("user_template", "")
        
        if not answer or not answer.strip():
            return []
        
        return await self._provider.parse_chunks(
            answer=answer,
            question=question,
            system_prompt=system,
            user_template=user_template,
        )

    async def chunk_philosophy(self, answer: str) -> list[ChunkResult]:
        philosophy_config = self._prompts.get("philosophy", {})
        system = philosophy_config.get("system", "")
        user_template = philosophy_config.get("user_template", "")
        
        if not answer or not answer.strip():
            return []
        
        return await self._provider.parse_philosophy(
            answer=answer,
            system_prompt=system,
            user_template=user_template,
        )


class EmbeddingService:
    def __init__(self, provider: Optional[LLMProvider] = None):
        self._provider = provider or get_llm_provider()

    async def embed_text(self, text: str) -> list[float]:
        result = await self._provider.embed(text)
        return result.embedding

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        
        results = await self._provider.embed_batch(texts)
        return [r.embedding for r in results]
