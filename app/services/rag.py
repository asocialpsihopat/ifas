"""
Сервис RAG (Retrieval Augmented Generation) для ответов на вопросы.

Содержит бизнес-логику для:
- Векторного поиска релевантных чанков
- Формирования контекста из найденных чанков
- Генерации ответа с использованием LLM

Classes:
    RagService: Сервис для обработки вопросов пользователей.
"""

from pathlib import Path

import yaml

from app.core.config import get_app_settings
from app.db.database import get_session_maker
from app.db.models import Chunk
from app.db.repositories import ChunkRepository
from app.llm.base import ChatMessage, LLMProvider
from app.llm.deepseek import get_llm_provider
from app.utils.llm import skip_llm_call
from app.utils.retry import async_retry


def sentiment_to_str(sentiment: float | str | None) -> str:
    """
    Конвертирует числовое значение sentiment в строку на русском языке.

    Args:
        sentiment: Числовое значение от -1 до 1, строка или None.

    Returns:
        str: Строковое представление (положительная/нейтральная/отрицательная).
    """
    if sentiment is None:
        return "нейтральная"

    if isinstance(sentiment, str):
        mapping = {
            "positive": "положительная",
            "положительная": "положительная",
            "negative": "отрицательная",
            "отрицательная": "отрицательная",
            "neutral": "нейтральная",
            "нейтральная": "нейтральная",
        }
        return mapping.get(sentiment, "нейтральная")

    if sentiment > 0.5:
        return "положительная"
    elif sentiment < -0.5:
        return "отрицательная"
    return "нейтральная"


class RagService:
    """
    Сервис для обработки вопросов пользователей через RAG.

    Выполняет следующие шаги:
    1. Генерирует эмбеддинг вопроса
    2. Ищет похожие чанки в базе данных
    3. Формирует контекст из найденных чанков
    4. Отправляет запрос в LLM с контекстом
    5. Возвращает ответ пользователю

    Attributes:
        _provider: LLM провайдер.
        _prompts: Загруженные промпты.
        _app_settings: Настройки приложения.
        _rag_settings: Настройки RAG.
    """

    def __init__(
        self,
        provider: LLMProvider | None = None,
        session_maker=None,
    ) -> None:
        """
        Инициализирует RAG сервис.

        Args:
            provider: LLM провайдер (опционально).
            session_maker: Фабрика сессий БД (опционально).
        """
        self._provider = provider or get_llm_provider()
        self._session_maker = session_maker
        self._prompts = self._load_prompts()
        self._app_settings = get_app_settings()
        self._rag_settings = self._app_settings.rag

    def _get_session_maker(self):
        """Возвращает фабрику сессий (ленивая инициализация)."""
        if self._session_maker is None:
            self._session_maker = get_session_maker()
        return self._session_maker

    def _load_prompts(self) -> dict:
        """
        Загружает промпты из YAML файла.

        Returns:
            dict: Словарь с промптами.
        """
        prompts_path = Path("config/prompts.yaml")
        if prompts_path.exists():
            with open(prompts_path) as f:
                return yaml.safe_load(f) or {}
        return {}

    @async_retry(max_attempts=3, delay=1.0, backoff=2.0)
    async def _search_chunks_with_retry(
        self,
        embedding: list[float],
        top_k: int,
    ) -> list[Chunk]:
        """
        Выполняет поиск чанков с retry логикой.

        Args:
            embedding: Эмбеддинг для поиска.
            top_k: Количество результатов.

        Returns:
            list[Chunk]: Найденные чанки.
        """
        async with self._get_session_maker()() as session:
            chunk_repo = ChunkRepository(session)
            return await chunk_repo.search_by_embedding(
                embedding=embedding,
                top_k=top_k,
            )

    @skip_llm_call(default_return=("LLM отключён. Обратитесь к администратору.", []))
    async def answer_question(
        self,
        question: str,
        conversation_history: list[tuple[str, str]],
        chunk_ids: list[int] | None = None,
    ) -> tuple[str, list[int]]:
        """
        Обрабатывает вопрос пользователя и возвращает ответ.

        Args:
            question: Текст вопроса пользователя.
            conversation_history: История предыдущих сообщений (вопрос-ответ).
            chunk_ids: ID чанков для контекста (опционально).

        Returns:
            tuple[str, list[int]]: Ответ и список ID использованных чанков.
        """
        # Получаем настройки RAG
        top_k = self._rag_settings.get("top_k", 10)
        history_limit = self._rag_settings.get("conversation_history_limit", 5)
        insufficient_message = self._rag_settings.get(
            "insufficient_data_message",
            "Извините, у меня недостаточно данных для ответа на этот вопрос.",
        )

        # Генерируем эмбеддинг вопроса
        query_embedding = await self._provider.embed(question)

        # Если переданы конкретные chunk_ids - используем их, иначе ищем по вектору
        if chunk_ids:
            async with self._get_session_maker()() as session:
                chunk_repo = ChunkRepository(session)
                chunks = []
                for cid in chunk_ids:
                    chunk = await chunk_repo.get_by_id(cid)
                    if chunk:
                        chunks.append(chunk)
        else:
            # Ищем похожие чанки в базе (с retry логикой)
            chunks = await self._search_chunks_with_retry(
                embedding=query_embedding.embedding,
                top_k=top_k,
            )

        # Если чанки не найдены - возвращаем сообщение о недостаточности данных
        if not chunks:
            return insufficient_message, []

        # Формируем контекст из найденных чанков
        context = self._build_context(chunks)
        history = self._build_history(conversation_history[-history_limit:])

        # Получаем промпты для RAG
        rag_config = self._prompts.get("rag", {})
        system_prompt = rag_config.get("system", "")

        # Формируем сообщения для LLM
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

        # Получаем ответ от LLM
        result = await self._provider.chat(
            messages=messages,
            system_prompt=system_prompt,
        )

        # Возвращаем ID использованных чанков
        used_chunk_ids = [chunk.id for chunk in chunks]

        return result.content, used_chunk_ids

    def _build_context(self, chunks: list[Chunk]) -> str:
        """
        Формирует контекст из списка чанков.

        Args:
            chunks: Список найденных чанков.

        Returns:
            str: Текст контекста для LLM.
        """
        context_parts = []
        for i, chunk in enumerate(chunks, 1):
            feedback_id = chunk.feedback_id
            sentiment_str = sentiment_to_str(chunk.sentiment)
            context_parts.append(
                f"[{i}] (отзыв #{feedback_id}, {sentiment_str}, {chunk.chunk_type}): {chunk.text}"
            )
        return "\n\n".join(context_parts)

    def _build_history(
        self,
        history: list[tuple[str, str]],
    ) -> str:
        """
        Формирует строку с историей разговора.

        Args:
            history: Список кортежей (вопрос, ответ).

        Returns:
            str: Текст истории для LLM.
        """
        if not history:
            return "История пуста."

        parts = []
        for i, (question, answer) in enumerate(history, 1):
            parts.append(f"Вопрос {i}: {question}\nОтвет {i}: {answer}")
        return "\n\n".join(parts)
