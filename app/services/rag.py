from pathlib import Path
from typing import Optional

import yaml

from app.core.config import get_app_settings
from app.db.database import async_session_maker
from app.db.models import Chunk
from app.db.repositories import ChunkRepository
from app.llm.base import LLMProvider, ChatMessage, ChatResult
from app.llm.deepseek import get_llm_provider


class RagService:
    def __init__(self, provider: Optional[LLMProvider] = None):
        self._provider = provider or get_llm_provider()
        self._prompts = self._load_prompts()
        self._app_settings = get_app_settings()
        self._rag_settings = self._app_settings.rag

    def _load_prompts(self) -> dict:
        prompts_path = Path("config/prompts.yaml")
        if prompts_path.exists():
            with open(prompts_path) as f:
                return yaml.safe_load(f) or {}
        return {}

    async def answer_question(
        self,
        question: str,
        conversation_history: list[tuple[str, str]],
        chunk_ids: Optional[list[int]] = None,
    ) -> tuple[str, list[int]]:
        top_k = self._rag_settings.get("top_k", 10)
        history_limit = self._rag_settings.get("conversation_history_limit", 5)
        insufficient_message = self._rag_settings.get(
            "insufficient_data_message",
            "Извините, у меня недостаточно данных для ответа на этот вопрос."
        )
        
        query_embedding = await self._provider.embed(question)
        
        async with async_session_maker() as session:
            chunk_repo = ChunkRepository(session)
            chunks = await chunk_repo.search_by_embedding(
                embedding=query_embedding.embedding,
                top_k=top_k,
            )
        
        if not chunks:
            return insufficient_message, []
        
        context = self._build_context(chunks)
        history = self._build_history(conversation_history[-history_limit:])
        
        rag_config = self._prompts.get("rag", {})
        system_prompt = rag_config.get("system", "")
        
        messages = [
            ChatMessage(
                role="user",
                content=rag_config.get("user_template", "").format(
                    context=context,
                    history=history,
                    question=question,
                ),
            )
        ]
        
        result: ChatResult = await self._provider.chat(
            messages=messages,
            system_prompt=system_prompt,
        )
        
        used_chunk_ids = [chunk.id for chunk in chunks]
        
        return result.content, used_chunk_ids

    def _build_context(self, chunks: list[Chunk]) -> str:
        context_parts = []
        for i, chunk in enumerate(chunks, 1):
            feedback_id = chunk.raw_feedback_id
            context_parts.append(
                f"[{i}] (отзыв #{feedback_id}, {chunk.sentiment}, {chunk.chunk_type}): {chunk.text}"
            )
        return "\n\n".join(context_parts)

    def _build_history(
        self,
        history: list[tuple[str, str]],
    ) -> str:
        if not history:
            return "История пуста."
        
        parts = []
        for i, (question, answer) in enumerate(history, 1):
            parts.append(f"Вопрос {i}: {question}\nОтвет {i}: {answer}")
        return "\n\n".join(parts)
