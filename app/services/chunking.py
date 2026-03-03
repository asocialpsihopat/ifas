"""
Сервисы для обработки текстов и работы с RAG.

Содержит бизнес-логику для:
- Разбиения ответов на смысловые чанки
- Генерации эмбеддингов
- Ответов на вопросы через RAG

Classes:
    ChunkingService: Сервис для разбиения текстов на чанки.
    EmbeddingService: Сервис для генерации эмбеддингов.
"""

from pathlib import Path
from typing import Optional

import yaml

from app.llm.base import LLMProvider, ChunkResult
from app.llm.deepseek import get_llm_provider


class ChunkingService:
    """
    Сервис для разбиения ответов респондентов на смысловые чанки.
    
    Использует LLM для семантического разбиения текста и извлечения
    метаданных (сентимент, темы, тип).
    
    Attributes:
        _provider: LLM провайдер для запросов к модели.
        _prompts: Загруженные промпты из конфигурации.
    """
    
    def __init__(self, provider: Optional[LLMProvider] = None) -> None:
        """
        Инициализирует сервис.
        
        Args:
            provider: LLM провайдер (опционально, используется по умолчанию).
        """
        self._provider = provider or get_llm_provider()
        self._prompts = self._load_prompts()

    def _load_prompts(self) -> dict:
        """
        Загружает промпты из YAML файла конфигурации.
        
        Returns:
            dict: Словарь с промптами.
        """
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
        """
        Разбивает ответ на вопрос на смысловые чанки.
        
        Args:
            answer: Текст ответа респондента.
            question: Вопрос, на который был дан ответ.
            
        Returns:
            list[ChunkResult]: Список чанков с извлеченными данными.
        """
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
        """
        Извлекает философские метафоры и ценности из ответа.
        
        Использует специальный промпт для обработки вопроса
        "Что такое Бессонница для вас?"
        
        Args:
            answer: Текст ответа на философский вопрос.
            
        Returns:
            list[ChunkResult]: Список метафор/ценностей.
        """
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
    """
    Сервис для генерации векторных представлений текстов.
    
    Используется для создания эмбеддингов чанков и запросов
    для векторного поиска.
    
    Attributes:
        _provider: LLM провайдер.
    """
    
    def __init__(self, provider: Optional[LLMProvider] = None) -> None:
        """
        Инициализирует сервис.
        
        Args:
            provider: LLM провайдер (опционально).
        """
        self._provider = provider or get_llm_provider()

    async def embed_text(self, text: str) -> list[float]:
        """
        Генерирует эмбеддинг для одного текста.
        
        Args:
            text: Текст для векторизации.
            
        Returns:
            list[float]: Векторное представление.
        """
        result = await self._provider.embed(text)
        return result.embedding

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """
        Генерирует эмбеддинги для списка текстов.
        
        Args:
            texts: Список текстов.
            
        Returns:
            list[list[float]]: Список векторных представлений.
        """
        if not texts:
            return []
        
        results = await self._provider.embed_batch(texts)
        return [r.embedding for r in results]
