"""
Общие фикстуры для pytest.

Содержит моки и фикстуры для:
- Асинхронных сессий базы данных
- LLM провайдеров
- Redis клиентов
- Celery задач
"""

import pytest
from typing import AsyncGenerator, Generator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest_asyncio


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
    provider.parse_philosophy = AsyncMock()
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
async def db_session_sqlite() -> AsyncGenerator[AsyncMock, None]:
    """
    Создает SQLite сессию для интеграционных тестов.
    
    Yields:
        AsyncMock: Мок сессии с SQLite.
    """
    from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
    
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False,
    )
    
    async with engine.begin() as conn:
        from app.db.database import Base
        await conn.run_sync(Base.metadata.create_all)
    
    async_session = async_sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )
    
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
        "job_field": "IT",
        "position": "Руководитель",
        "answers": {
            "Что такое «Бессонница» для вас?": "Это свобода и самовыражение",
            "Что на «Бессоннице—2025» было сделано особенно круто?": "Волонтеры",
        },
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
        "raw_feedback_id": 1,
        "text": "Это свобода и самовыражение",
        "embedding": [0.1, 0.2, 0.3],
        "sentiment": "positive",
        "topics": ["свобода", "творчество"],
        "chunk_type": "philosophy",
        "metadata": {
            "year": 2025,
            "age": "18—24",
        },
    }


@pytest.fixture
def sample_csv_content() -> str:
    """
    Возвращает пример содержимого CSV файла.
    
    Returns:
        str: CSV данные в виде строки.
    """
    return """Сколько вам лет?,В какой сфере вы работаете?,Какая у вас позиция?,Что такое «Бессонница» для вас?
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
    service.answer_question = AsyncMock(
        return_value=("Ответ на вопрос", [1, 2, 3])
    )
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
        "model": "text-embedding-3-small",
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


# Патчи для внедрения зависимостей

@pytest.fixture(autouse=True)
def patch_dependencies():
    """
    Автоматически патчит зависимости для всех тестов.
    """
    with patch('app.db.database.async_session_maker', new_callable=AsyncMock):
        with patch('app.core.config.get_settings'):
            with patch('app.core.config.get_app_settings'):
                yield
