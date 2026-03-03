import json
import yaml
from pathlib import Path
from typing import Optional

import openai

from app.core.config import get_settings, get_app_settings
from app.llm.base import (
    LLMProvider,
    ChunkResult,
    EmbeddingResult,
    ChatMessage,
    ChatResult,
)


class DeepSeekProvider(LLMProvider):
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        embedding_model: Optional[str] = None,
    ):
        settings = get_settings()
        app_settings = get_app_settings()
        
        self._client = openai.AsyncOpenAI(
            api_key=api_key or settings.openai_api_key,
            base_url=base_url or settings.openai_base_url,
        )
        self._model = model or settings.openai_model
        self._embedding_model = embedding_model or settings.openai_embedding_model
        self._embedding_dim = settings.openai_embedding_dim
        
        prompts_path = Path("config/prompts.yaml")
        if prompts_path.exists():
            with open(prompts_path) as f:
                self._prompts = yaml.safe_load(f)
        else:
            self._prompts = {}

    async def chat(
        self,
        messages: list[ChatMessage],
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
    ) -> ChatResult:
        if system_prompt:
            messages = [ChatMessage(role="system", content=system_prompt)] + messages
        
        response = await self._client.chat.completions.create(
            model=self._model,
            messages=[{"role": m.role, "content": m.content} for m in messages],
            temperature=temperature,
        )
        
        return ChatResult(
            content=response.choices[0].message.content,
            model=response.model,
            usage={
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens,
            },
        )

    async def embed(self, text: str) -> EmbeddingResult:
        response = await self._client.embeddings.create(
            model=self._embedding_model,
            input=text,
        )
        
        return EmbeddingResult(
            embedding=response.data[0].embedding,
            model=self._embedding_model,
        )

    async def embed_batch(self, texts: list[str]) -> list[EmbeddingResult]:
        response = await self._client.embeddings.create(
            model=self._embedding_model,
            input=texts,
        )
        
        results = []
        for item in response.data:
            results.append(EmbeddingResult(
                embedding=item.embedding,
                model=self._embedding_model,
            ))
        
        results.sort(key=lambda x: x.embedding[0])
        return results

    async def parse_chunks(
        self,
        answer: str,
        question: str,
        system_prompt: str,
        user_template: str,
    ) -> list[ChunkResult]:
        user_content = user_template.format(question=question, answer=answer)
        
        messages = [ChatMessage(role="user", content=user_content)]
        result = await self.chat(messages, system_prompt=system_prompt)
        
        try:
            chunks_data = json.loads(result.content)
            return [
                ChunkResult(
                    text=chunk["text"],
                    sentiment=chunk["sentiment"],
                    topics=chunk.get("topics", [])[:3],
                    chunk_type=chunk.get("type", "general"),
                )
                for chunk in chunks_data
            ]
        except (json.JSONDecodeError, KeyError) as e:
            return []

    async def parse_philosophy(
        self,
        answer: str,
        system_prompt: str,
        user_template: str,
    ) -> list[ChunkResult]:
        user_content = user_template.format(answer=answer)
        
        messages = [ChatMessage(role="user", content=user_content)]
        result = await self.chat(messages, system_prompt=system_prompt)
        
        try:
            chunks_data = json.loads(result.content)
            return [
                ChunkResult(
                    text=chunk["text"],
                    sentiment=chunk.get("sentiment", "positive"),
                    topics=chunk.get("topics", []),
                    chunk_type="philosophy",
                )
                for chunk in chunks_data
            ]
        except (json.JSONDecodeError, KeyError) as e:
            return []


def get_llm_provider() -> LLMProvider:
    return DeepSeekProvider()
