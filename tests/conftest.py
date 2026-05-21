"""
Общие фикстуры для pytest.

Содержит моки и фикстуры для:
- Асинхронных сессий базы данных
- LLM провайдеров
- Redis клиентов
- Celery задач
"""

from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio


@pytest.fixture(autouse=True)
def mock_llm_settings():
    """
    Автоматически мокает настройки LLM для всех тестов.
    """
    mock_settings = MagicMock()
    mock_settings.llm_enabled = True
    mock_settings.openai_api_key = "test-key"
    mock_settings.openai_base_url = "https://openrouter.ai/v1"
    mock_settings.openai_model = "deepseek/deepseek-chat"
    mock_settings.openai_embedding_model = "qwen/qwen3-embedding-8B"
    mock_settings.openai_embedding_dim = 1024

    patches = [
        patch("app.core.config.get_settings", return_value=mock_settings),
        patch("app.utils.llm.get_settings", return_value=mock_settings),
    ]

    for p in patches:
        p.start()

    with patch("app.core.config.get_app_settings"):
        with patch("app.db.database.async_session_maker", new_callable=AsyncMock):
            yield

    for p in patches:
        p.stop()


@pytest.fixture
def mock_session() -> AsyncMock:
    """
    Создает мок асинхронной сессии SQLAlchemy.

    Returns:
        AsyncMock: Настроенный мок сессии.
    """
    session = AsyncMock()
    session.execute = AsyncMock()
    session.add = AsyncMock()
    session.add_all = AsyncMock()
    session.flush = AsyncMock()
    session.commit = AsyncMock()
    session.refresh = AsyncMock()
    session.delete = AsyncMock()
    session.close = AsyncMock()
    return session


@pytest.fixture
def mock_llm_provider() -> AsyncMock:
    """
    Создает мок LLM провайдера.

    Returns:
        AsyncMock: Настроенный мок провайдера.
    """
    provider = AsyncMock()
    provider.chat = AsyncMock()
    provider.embed = AsyncMock()
    provider.embed_batch = AsyncMock()
    provider.parse_chunks = AsyncMock()
    return provider


@pytest.fixture
def mock_redis() -> AsyncMock:
    """
    Создает мок Redis клиента.

    Returns:
        AsyncMock: Настроенный мок Redis.
    """
    redis = AsyncMock()
    redis.lpush = AsyncMock()
    redis.ltrim = AsyncMock()
    redis.lrange = AsyncMock()
    redis.expire = AsyncMock()
    redis.delete = AsyncMock()
    redis.sadd = AsyncMock()
    redis.smembers = AsyncMock()
    redis.close = AsyncMock()
    return redis


@pytest.fixture
def mock_celery_task() -> MagicMock:
    """
    Создает мок Celery задачи.

    Returns:
        MagicMock: Настроенный мок задачи.
    """
    task = MagicMock()
    task.delay = MagicMock()
    task.apply_async = MagicMock()
    task.s = MagicMock()
    return task


@pytest_asyncio.fixture
async def db_session_sqlite() -> AsyncGenerator[AsyncMock]:
    """
    Создает SQLite сессию для интеграционных тестов.

    Yields:
        AsyncMock: Мок сессии с SQLite.
    """
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False,
    )

    async with engine.begin() as conn:
        from app.db.database import Base

        await conn.run_sync(Base.metadata.create_all)

    async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with async_session() as session:
        yield session

    await engine.dispose()


@pytest.fixture
def sample_feedback_data() -> dict:
    """
    Возвращает пример данных отзыва для тестов.

    Returns:
        dict: Словарь с тестовыми данными.
    """
    return {
        "id": 1,
        "year": 2025,
        "age": "18—24",
        "occupation": "IT",
        "position": "Руководитель",
        "answered_at": None,
        "headline": "Отличный фестиваль",
        "overall_sentiment": 0.8,
        "is_detailed": True,
        "main_topics": ["атмосфера"],
        "writing_style": "восторженный",
        "response_length": 100,
    }


@pytest.fixture
def sample_chunk_data() -> dict:
    """
    Возвращает пример данных чанка для тестов.

    Returns:
        dict: Словарь с тестовыми данными.
    """
    return {
        "id": 1,
        "feedback_id": 1,
        "text": "Это свобода и самовыражение",
        "embedding": [0.1, 0.2, 0.3],
        "sentiment": 0.8,
        "topics": ["свобода", "творчество"],
        "chunk_type": "personal",
    }


@pytest.fixture
def sample_csv_content() -> str:
    """
    Возвращает пример содержимого CSV файла.

    Returns:
        str: CSV данные в виде строки.
    """
    from tools.config import get_question_mapping

    questions = get_question_mapping()
    personal_question = questions.get("personal", "Что такое «Бессонница» для вас?")

    return f"""Сколько вам лет?,В какой сфере вы работаете?,Какая у вас позиция?,{personal_question}
18—24,IT,Руководитель,Это свобода
25—34,Маркетинг,Специалист,Это друзья"""


@pytest.fixture
def mock_rag_service() -> AsyncMock:
    """
    Создает мок RAG сервиса.

    Returns:
        AsyncMock: Настроенный мок RAG сервиса.
    """
    service = AsyncMock()
    service.answer_question = AsyncMock(return_value=("Ответ на вопрос", [1, 2, 3]))
    return service


@pytest.fixture
def mock_embedding_result() -> dict:
    """
    Возвращает мок результата эмбеддинга.

    Returns:
        dict: Данные эмбеддинга.
    """
    return {
        "embedding": [0.1, 0.2, 0.3],
        "model": "qwen/qwen3-embedding-8B",
    }


@pytest.fixture
def mock_chat_result() -> dict:
    """
    Возвращает мок результата чата.

    Returns:
        dict: Данные ответа чата.
    """
    return {
        "content": "Сгенерированный ответ",
        "model": "deepseek-chat",
        "usage": {
            "prompt_tokens": 100,
            "completion_tokens": 50,
            "total_tokens": 150,
        },
    }
