"""
Абстрактные интерфейсы для LLM провайдеров.

Содержит базовые классы и dataclasses для работы с различными
LLM провайдерами (DeepSeek, OpenAI и др.). Позволяет легко
добавлять новые провайдеры без изменения бизнес-логики.

Classes:
    LLMProvider: Абстрактный базовый класс для LLM провайдеров.
    
Dataclasses:
    ChunkResult: Результат разбиения ответа на чанки.
    EmbeddingResult: Результат генерации эмбеддинга.
    ChatMessage: Сообщение для чата.
    ChatResult: Результат чата с LLM.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


@dataclass
class ChunkResult:
    """
    Результат разбиения ответа на смысловые чанки.
    
    Attributes:
        text: Текст чанка.
        sentiment: Сентимент (positive/neutral/negative).
        topics: Список тем/тегов.
        chunk_type: Тип чанка (problem/praise/idea/philosophy/general).
    """
    text: str
    sentiment: str
    topics: list[str]
    chunk_type: str


@dataclass
class EmbeddingResult:
    """
    Результат генерации векторного представления текста.
    
    Attributes:
        embedding: Список чисел (вектор).
        model: Название модели, которая использовалась.
    """
    embedding: list[float]
    model: str


@dataclass
class ChatMessage:
    """
    Сообщение для чата с LLM.
    
    Attributes:
        role: Роль (system/user/assistant).
        content: Текст сообщения.
    """
    role: str
    content: str


@dataclass
class ChatResult:
    """
    Результат ответа от LLM.
    
    Attributes:
        content: Текст ответа.
        model: Название использованной модели.
        usage: Словарь с информацией об использовании токенов.
    """
    content: str
    model: str
    usage: dict


class LLMProvider(ABC):
    """
    Абстрактный базовый класс для LLM провайдеров.
    
    Определяет интерфейс для взаимодействия с различными LLM API.
    Реализации должны предоставлять методы для:
    - Чат-взаимодействия
    - Генерации эмбеддингов
    - Разбиения текста на чанки
    
    Example:
        class DeepSeekProvider(LLMProvider):
            async def chat(self, messages, system_prompt=None):
                ...
    """
    
    @abstractmethod
    async def chat(
        self,
        messages: list[ChatMessage],
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
    ) -> ChatResult:
        """
        Отправляет сообщения в LLM и получает ответ.
        
        Args:
            messages: Список сообщений для контекста.
            system_prompt: Системный промпт (опционально).
            temperature: Температура генерации (0.0 - 2.0).
            
        Returns:
            ChatResult: Ответ от LLM.
        """
        pass

    @abstractmethod
    async def embed(self, text: str) -> EmbeddingResult:
        """
        Генерирует векторное представление текста.
        
        Args:
            text: Текст для векторизации.
            
        Returns:
            EmbeddingResult: Векторное представление.
        """
        pass

    @abstractmethod
    async def embed_batch(self, texts: list[str]) -> list[EmbeddingResult]:
        """
        Генерирует векторные представления для списка текстов.
        
        Args:
            texts: Список текстов для векторизации.
            
        Returns:
            list[EmbeddingResult]: Список векторных представлений.
        """
        pass

    @abstractmethod
    async def parse_chunks(
        self,
        answer: str,
        question: str,
        system_prompt: str,
        user_template: str,
    ) -> list[ChunkResult]:
        """
        Разбивает ответ на смысловые чанки с помощью LLM.
        
        Args:
            answer: Текст ответа респондента.
            question: Вопрос, на который был дан ответ.
            system_prompt: Системный промпт с инструкциями.
            user_template: Шаблон пользовательского промпта.
            
        Returns:
            list[ChunkResult]: Список чанков.
        """
        pass

    @abstractmethod
    async def parse_philosophy(
        self,
        answer: str,
        system_prompt: str,
        user_template: str,
    ) -> list[ChunkResult]:
        """
        Извлекает философские метафоры и ценности из ответа.
        
        Args:
            answer: Текст ответа на вопрос о философии.
            system_prompt: Системный промпт.
            user_template: Шаблон пользовательского промпта.
            
        Returns:
            list[ChunkResult]: Список метафор/ценностей.
        """
        pass
