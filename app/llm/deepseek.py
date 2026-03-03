"""
Провайдер для работы с DeepSeek API.

Содержит реализацию LLMProvider для DeepSeek модели.
Позволяет выполнять чат-взаимодействие, генерировать эмбеддинги
и разбивать тексты на смысловые чанки.

Classes:
    DeepSeekProvider: Реализация LLM провайдера для DeepSeek.
    get_llm_provider: Фабричная функция для получения провайдера.
"""

import json
from pathlib import Path
from typing import Optional

import yaml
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
    """
    Реализация LLM провайдера для DeepSeek API.
    
    Обеспечивает взаимодействие с DeepSeek Chat API и Embedding API.
    Загружает промпты из конфигурационного YAML файла.
    
    Attributes:
        _client: Асинхронный клиент OpenAI.
        _model: Название модели для чата.
        _embedding_model: Название модели для эмбеддингов.
        _embedding_dim: Размерность эмбеддингов.
        _prompts: Загруженные промпты из YAML.
        
    Example:
        provider = DeepSeekProvider()
        result = await provider.chat([ChatMessage(role="user", content="Привет")])
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        embedding_model: Optional[str] = None,
    ) -> None:
        """
        Инициализирует провайдер с настройками из окружения.
        
        Args:
            api_key: API ключ (опционально, из переменных окружения).
            base_url: Базовый URL API (опционально).
            model: Название модели (опционально).
            embedding_model: Модель эмбеддингов (опционально).
        """
        settings = get_settings()
        
        self._client = openai.AsyncOpenAI(
            api_key=api_key or settings.openai_api_key,
            base_url=base_url or settings.openai_base_url,
        )
        self._model = model or settings.openai_model
        self._embedding_model = embedding_model or settings.openai_embedding_model
        self._embedding_dim = settings.openai_embedding_dim
        
        # Загружаем промпты из YAML файла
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
        """
        Отправляет сообщения в DeepSeek и получает ответ.
        
        Args:
            messages: Список сообщений.
            system_prompt: Системный промпт.
            temperature: Температура генерации.
            
        Returns:
            ChatResult: Ответ от модели.
        """
        # Добавляем системный промпт в начало
        if system_prompt:
            messages = [ChatMessage(role="system", content=system_prompt)] + messages
        
        # Вызываем API
        response = await self._client.chat.completions.create(
            model=self._model,
            messages=[{"role": m.role, "content": m.content} for m in messages],
            temperature=temperature,
        )
        
        # Извлекаем данные из ответа
        return ChatResult(
            content=response.choices[0].message.content or "",
            model=response.model,
            usage={
                "prompt_tokens": response.usage.prompt_tokens if response.usage else 0,
                "completion_tokens": response.usage.completion_tokens if response.usage else 0,
                "total_tokens": response.usage.total_tokens if response.usage else 0,
            },
        )

    async def embed(self, text: str) -> EmbeddingResult:
        """
        Генерирует эмбеддинг для одного текста.
        
        Args:
            text: Текст для векторизации.
            
        Returns:
            EmbeddingResult: Векторное представление.
        """
        response = await self._client.embeddings.create(
            model=self._embedding_model,
            input=text,
        )
        
        return EmbeddingResult(
            embedding=response.data[0].embedding,
            model=self._embedding_model,
        )

    async def embed_batch(self, texts: list[str]) -> list[EmbeddingResult]:
        """
        Генерирует эмбеддинги для списка текстов.
        
        Args:
            texts: Список текстов для векторизации.
            
        Returns:
            list[EmbeddingResult]: Список векторных представлений.
        """
        if not texts:
            return []
            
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
        """
        Разбивает ответ на смысловые чанки.
        
        Args:
            answer: Текст ответа.
            question: Вопрос, на который дан ответ.
            system_prompt: Системный промпт.
            user_template: Шаблон для форматирования.
            
        Returns:
            list[ChunkResult]: Список чанков.
        """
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
        except (json.JSONDecodeError, KeyError):
            return []

    async def parse_philosophy(
        self,
        answer: str,
        system_prompt: str,
        user_template: str,
    ) -> list[ChunkResult]:
        """
        Извлекает философские метафоры и ценности.
        
        Args:
            answer: Текст ответа.
            system_prompt: Системный промпт.
            user_template: Шаблон для форматирования.
            
        Returns:
            list[ChunkResult]: Список метафор/ценностей.
        """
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
        except (json.JSONDecodeError, KeyError):
            return []


def get_llm_provider() -> LLMProvider:
    """
    Фабричная функция для получения экземпляра LLM провайдера.
    
    Returns:
        LLMProvider: Экземпляр DeepSeekProvider.
    """
    return DeepSeekProvider()
