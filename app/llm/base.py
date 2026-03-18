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

Constants:
    TOOL_ANALYZE_CHUNKS: Schema для function calling анализа чанков.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass

TOOL_ANALYZE_CHUNKS = {
    "type": "function",
    "function": {
        "name": "analyze_chunks",
        "description": "Анализирует текст и разбивает на смысловые чанки",
        "parameters": {
            "type": "object",
            "properties": {
                "chunks": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "text": {"type": "string"},
                            "sentiment": {
                                "type": "number",
                                "description": "Оценка от -1 (очень негативная) до 1 (очень позитивная)",
                            },
                            "topics": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "До 3 тем на русском языке",
                            },
                        },
                        "required": ["text", "sentiment", "topics"],
                    },
                }
            },
            "required": ["chunks"],
        },
    },
}


@dataclass
class ChunkResult:
    """
    Результат разбиения отзыва на смысловые чанки.

    Attributes:
        text: Текст чанка.
        sentiment: Сентимент (-1.0 до 1.0).
        topics: Список тем на русском языке (до 3).
        chunk_type: Тип чанка (vibe/praise/problem/solution/proposal).
        feedback_id: ID отзыва (для batch-обработки).
    """

    text: str
    sentiment: float
    topics: list[str]
    chunk_type: str
    feedback_id: int | None = None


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
        system_prompt: str | None = None,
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
        question_type: str,
        system_prompt: str,
        user_template: str,
    ) -> list[ChunkResult]:
        """
        Разбивает ответ на смысловые чанки с помощью LLM.

        Args:
            answer: Текст ответа респондента.
            question: Вопрос, на который был дан ответ.
            question_type: Тип вопроса (vibe/praise/problems/ideas).
            system_prompt: Системный промпт с инструкциями.
            user_template: Шаблон пользовательского промпта.

        Returns:
            list[ChunkResult]: Список чанков.
        """
        pass

    @abstractmethod
    async def parse_chunks_batch(
        self,
        feedbacks: list[dict],
        system_prompt: str,
        user_template: str,
    ) -> list[ChunkResult]:
        """
        Разбивает несколько ответов на чанки за один LLM вызов.

        Args:
            feedbacks: Список словарей с ключами:
                - feedback_id: int
                - question: str
                - question_type: str
                - answer: str
            system_prompt: Системный промпт с инструкциями.
            user_template: Шаблон пользовательского промпта.

        Returns:
            list[ChunkResult]: Список чанков от всех отзывов.
        """
        pass
