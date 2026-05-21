"""
Тесты для дополнительных репозиториев, событий и утилит.

Содержит тесты для:
- QuestionRepository (get_all, find_by_text, increment_cache_hits)
- FeedbackAnswerRepository
- ChunkRelationRepository
- FeedbackRepository (delete, set_processed)
- Event emitter/handlers
- skip_llm_call decorator
"""

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


@pytest.mark.skip(reason="FeedbackChunkingStats удалена - используется FeedbackBatch")
class TestFeedbackChunkingStatsModel:
    """Тесты для модели FeedbackChunkingStats."""

    def test_create_feedback_chunking_stats_full(self):
        """Тест создания статистики с полными данными."""
        pass  # Удалено


@pytest.mark.skip(
    reason="FeedbackChunkingStatsRepository удалён - используется FeedbackBatchRepository"
)
class TestFeedbackChunkingStatsRepository:
    """Тесты для FeedbackChunkingStatsRepository."""

    @pytest.mark.asyncio
    async def test_create_stats(self):
        """Тест создания записи статистики."""
        pass  # Удалено


class TestQuestionRepositoryMethods:
    """Тесты для QuestionRepository."""

    @pytest.mark.asyncio
    async def test_get_all_questions(self):
        """Тест получения всех вопросов с пагинацией."""
        mock_session = AsyncMock()

        mock_question = MagicMock()
        mock_question.id = 1
        mock_question.text = "Как организовать мероприятие?"
        mock_question.cache_hits = 10

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_question]
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import QuestionRepository

        repo = QuestionRepository(mock_session)
        results = await repo.get_all(limit=50, offset=0)

        assert len(results) == 1
        assert results[0].id == 1
        mock_session.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_all_questions_empty(self):
        """Тест получения вопросов когда их нет."""
        mock_session = AsyncMock()

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import QuestionRepository

        repo = QuestionRepository(mock_session)
        results = await repo.get_all()

        assert results == []

    @pytest.mark.asyncio
    async def test_find_by_text(self):
        """Тест поиска вопроса по тексту."""
        mock_session = AsyncMock()

        mock_question = MagicMock()
        mock_question.id = 5
        mock_question.text = "Что было лучше всего?"

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_question]
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import QuestionRepository

        repo = QuestionRepository(mock_session)
        results = await repo.find_by_text("Что было лучше всего?")

        assert len(results) == 1
        assert results[0].id == 5

    @pytest.mark.asyncio
    async def test_find_by_text_not_found(self):
        """Тест поиска когда вопрос не найден."""
        mock_session = AsyncMock()

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import QuestionRepository

        repo = QuestionRepository(mock_session)
        results = await repo.find_by_text("Несуществующий вопрос")

        assert results == []

    @pytest.mark.asyncio
    async def test_increment_cache_hits_success(self):
        """Тест увеличения счётчика обращений."""
        mock_session = AsyncMock()

        mock_result = MagicMock()
        type(mock_result).rowcount = property(lambda self: 1)
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.flush = AsyncMock()

        from app.db.repositories import QuestionRepository

        repo = QuestionRepository(mock_session)
        result = await repo.increment_cache_hits(1)

        assert result is True

    @pytest.mark.asyncio
    async def test_increment_cache_hits_not_found(self):
        """Тест увеличения счётчика когда вопрос не найден."""
        mock_session = AsyncMock()

        mock_result = MagicMock()
        type(mock_result).rowcount = property(lambda self: 0)
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.flush = AsyncMock()

        from app.db.repositories import QuestionRepository

        repo = QuestionRepository(mock_session)
        result = await repo.increment_cache_hits(999)

        assert result is False


class TestFeedbackAnswerRepository:
    """Тесты для FeedbackAnswerRepository."""

    @pytest.mark.asyncio
    async def test_create_answer(self):
        """Тест создания ответа на вопрос."""
        mock_session = MagicMock()
        mock_session.flush = AsyncMock()
        mock_session.refresh = AsyncMock()

        from app.db.repositories import FeedbackAnswerRepository

        repo = FeedbackAnswerRepository(mock_session)

        result = await repo.create(
            feedback_id=1,
            question_type="praise",
            answer_text="Отличная организация!",
            headline="Прекрасный опыт",
            sentiment=0.9,
            is_detailed=True,
            detailed_topics=["атмосфера", "музыка"],
        )

        mock_session.add.assert_called_once()
        mock_session.flush.assert_called_once()
        assert result.question_type == "praise"

    @pytest.mark.asyncio
    async def test_create_batch_answers(self):
        """Тест создания нескольких ответов."""
        mock_session = MagicMock()
        mock_session.flush = AsyncMock()
        mock_session.refresh = AsyncMock()

        from app.db.repositories import FeedbackAnswerRepository

        repo = FeedbackAnswerRepository(mock_session)

        answers_data = [
            {"question_type": "praise", "headline": "Хорошо", "sentiment": 0.8},
            {"question_type": "problem", "headline": "Плохо", "sentiment": -0.5},
        ]

        results = await repo.create_batch(feedback_id=1, answers_data=answers_data)

        mock_session.add_all.assert_called_once()
        assert len(results) == 2

    @pytest.mark.asyncio
    async def test_get_by_id(self):
        """Тест получения ответа по ID."""
        mock_session = AsyncMock()

        mock_answer = MagicMock()
        mock_answer.id = 10
        mock_answer.question_type = "personal"

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_answer
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import FeedbackAnswerRepository

        repo = FeedbackAnswerRepository(mock_session)
        result = await repo.get_by_id(10)

        assert result is not None
        assert result.id == 10

    @pytest.mark.asyncio
    async def test_get_by_feedback_id(self):
        """Тест получения всех ответов отзыва."""
        mock_session = AsyncMock()

        mock_answer1 = MagicMock()
        mock_answer1.id = 1
        mock_answer1.question_type = "praise"

        mock_answer2 = MagicMock()
        mock_answer2.id = 2
        mock_answer2.question_type = "problem"

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_answer1, mock_answer2]
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import FeedbackAnswerRepository

        repo = FeedbackAnswerRepository(mock_session)
        results = await repo.get_by_feedback_id(1)

        assert len(results) == 2

    @pytest.mark.asyncio
    async def test_get_by_feedback_and_type(self):
        """Тест получения ответа по ID отзыва и типу."""
        mock_session = AsyncMock()

        mock_answer = MagicMock()
        mock_answer.id = 5

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_answer
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import FeedbackAnswerRepository

        repo = FeedbackAnswerRepository(mock_session)
        result = await repo.get_by_feedback_and_type(1, "praise")

        assert result is not None
        assert result.id == 5

    @pytest.mark.asyncio
    async def test_update_answer(self):
        """Тест обновления ответа."""
        mock_session = AsyncMock()

        mock_answer = MagicMock()
        mock_answer.id = 5
        mock_answer.headline = "Старый заголовок"
        mock_answer.sentiment = 0.5

        mock_result_get = MagicMock()
        mock_result_get.scalar_one_or_none.return_value = mock_answer

        mock_result_update = MagicMock()
        mock_result_update.scalar_one_or_none.return_value = mock_answer

        mock_session.execute = AsyncMock(return_value=mock_result_update)
        mock_session.flush = AsyncMock()

        from app.db.repositories import FeedbackAnswerRepository

        repo = FeedbackAnswerRepository(mock_session)
        result = await repo.update_by_feedback_and_type(
            feedback_id=1,
            question_type="praise",
            headline="Новый заголовок",
            sentiment=0.9,
        )

        assert result is not None
        assert result.headline == "Новый заголовок"
        assert result.sentiment == 0.9

    @pytest.mark.asyncio
    async def test_delete_by_feedback_id(self):
        """Тест удаления ответов по ID отзыва."""
        mock_session = AsyncMock()

        mock_result = MagicMock()
        type(mock_result).rowcount = property(lambda self: 3)
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.flush = AsyncMock()

        from app.db.repositories import FeedbackAnswerRepository

        repo = FeedbackAnswerRepository(mock_session)
        count = await repo.delete_by_feedback_id(1)

        assert count == 3


@pytest.mark.skip(
    reason="ChunkRelationRepository отключён - таблица chunk_relations не используется"
)
class TestChunkRelationRepository:
    """Тесты для ChunkRelationRepository."""

    @pytest.mark.asyncio
    async def test_create_relation(self):
        """Тест создания связи между чанками."""
        mock_session = AsyncMock()
        mock_session.flush = AsyncMock()
        mock_session.refresh = AsyncMock()

        from app.db.repositories import ChunkRelationRepository

        repo = ChunkRelationRepository(mock_session)

        result = await repo.create(
            source_chunk_id=1,
            target_chunk_id=2,
            confidence=0.85,
        )

        mock_session.add.assert_called_once()
        assert result.source_chunk_id == 1
        assert result.target_chunk_id == 2
        assert result.confidence == 0.85

    @pytest.mark.asyncio
    async def test_create_batch_relations(self):
        """Тест создания нескольких связей."""
        mock_session = AsyncMock()
        mock_session.flush = AsyncMock()
        mock_session.refresh = AsyncMock()

        from app.db.repositories import ChunkRelationRepository

        repo = ChunkRelationRepository(mock_session)

        relations_data = [
            {"source_chunk_id": 1, "target_chunk_id": 2, "confidence": 0.9},
            {"source_chunk_id": 3, "target_chunk_id": 4, "confidence": 0.7},
        ]

        results = await repo.create_batch(relations_data)

        mock_session.add_all.assert_called_once()
        assert len(results) == 2

    @pytest.mark.asyncio
    async def test_get_by_id(self):
        """Тест получения связи по ID."""
        mock_session = AsyncMock()

        mock_relation = MagicMock()
        mock_relation.id = 1

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_relation
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import ChunkRelationRepository

        repo = ChunkRelationRepository(mock_session)
        result = await repo.get_by_id(1)

        assert result is not None
        assert result.id == 1

    @pytest.mark.asyncio
    async def test_get_by_source_chunk_id(self):
        """Тест получения связей по ID исходного чанка."""
        mock_session = AsyncMock()

        mock_relation = MagicMock()
        mock_relation.id = 1

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_relation]
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import ChunkRelationRepository

        repo = ChunkRelationRepository(mock_session)
        results = await repo.get_by_source_chunk_id(1)

        assert len(results) == 1

    @pytest.mark.asyncio
    async def test_get_by_target_chunk_id(self):
        """Тест получения связей по ID целевого чанка."""
        mock_session = AsyncMock()

        mock_relation = MagicMock()
        mock_relation.id = 1

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_relation]
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import ChunkRelationRepository

        repo = ChunkRelationRepository(mock_session)
        results = await repo.get_by_target_chunk_id(2)

        assert len(results) == 1


class TestFeedbackRepositoryMethods:
    """Тесты для дополнительных методов FeedbackRepository."""

    @pytest.mark.asyncio
    async def test_delete_feedback(self):
        """Тест удаления отзыва."""
        mock_session = AsyncMock()

        mock_feedback = MagicMock()
        mock_feedback.id = 1

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_feedback

        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.delete = AsyncMock()
        mock_session.flush = AsyncMock()

        from app.db.repositories import FeedbackRepository

        repo = FeedbackRepository(mock_session)
        result = await repo.delete(1)

        assert result is True
        mock_session.delete.assert_called_once_with(mock_feedback)

    @pytest.mark.asyncio
    async def test_delete_feedback_not_found(self):
        """Тест удаления несуществующего отзыва."""
        mock_session = AsyncMock()

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import FeedbackRepository

        repo = FeedbackRepository(mock_session)
        result = await repo.delete(999)

        assert result is False

    @pytest.mark.asyncio
    async def test_set_processed(self):
        """Тест установки признака обработки."""
        mock_session = AsyncMock()

        mock_feedback = MagicMock()
        mock_feedback.id = 1
        mock_feedback.is_processed = False

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_feedback
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.flush = AsyncMock()

        from app.db.repositories import FeedbackRepository

        repo = FeedbackRepository(mock_session)
        result = await repo.set_processed(1, True)

        assert result is True
        assert mock_feedback.is_processed is True

    @pytest.mark.asyncio
    async def test_set_processed_not_found(self):
        """Тест установки признака для несуществующего отзыва."""
        mock_session = AsyncMock()

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import FeedbackRepository

        repo = FeedbackRepository(mock_session)
        result = await repo.set_processed(999)

        assert result is False


class TestEventEmitter:
    """Тесты для EventEmitter."""

    def test_subscribe_and_emit(self):
        """Тест подписки и испускания события."""
        from app.events import ChunkCreated, EventEmitter

        emitter = EventEmitter()

        received_events = []

        def handler(event: ChunkCreated) -> None:
            received_events.append(event)

        emitter.subscribe(ChunkCreated, handler)

        event = ChunkCreated(
            chunk_id=1,
            text="Test chunk",
            feedback_id=1,
            chunk_type="praise",
            timestamp=datetime.utcnow(),
        )
        emitter.emit(event)

        assert len(received_events) == 1
        assert received_events[0].chunk_id == 1

    def test_emit_multiple_handlers(self):
        """Тест нескольких обработчиков для одного события."""
        from app.events import EventEmitter, QuestionCreated

        emitter = EventEmitter()

        call_count = [0, 0]

        def handler1(event: QuestionCreated) -> None:
            call_count[0] += 1

        def handler2(event: QuestionCreated) -> None:
            call_count[1] += 1

        emitter.subscribe(QuestionCreated, handler1)
        emitter.subscribe(QuestionCreated, handler2)

        event = QuestionCreated(
            question_id=1,
            text="Test question",
            timestamp=datetime.utcnow(),
        )
        emitter.emit(event)

        assert call_count[0] == 1
        assert call_count[1] == 1

    def test_emit_handler_exception_does_not_propagate(self):
        """Тест что исключение в обработчике не распространяется."""
        # Настраиваем логирование перед тестом
        from app.core.logging import configure_logging

        configure_logging()

        from app.events import ChunkCreated, EventEmitter

        emitter = EventEmitter()

        call_count = [0]

        def failing_handler(event: ChunkCreated) -> None:
            raise ValueError("Handler failed")

        def success_handler(event: ChunkCreated) -> None:
            call_count[0] += 1

        emitter.subscribe(ChunkCreated, failing_handler)
        emitter.subscribe(ChunkCreated, success_handler)

        event = ChunkCreated(
            chunk_id=1,
            text="Test",
            feedback_id=1,
            chunk_type="praise",
            timestamp=datetime.utcnow(),
        )

        # Не должно выбросить исключение, и следующий обработчик должен вызваться
        emitter.emit(event)

        # Следующий обработчик должен быть вызван несмотря на исключение первого
        assert call_count[0] == 1

    def test_get_event_emitter_singleton(self):
        """Тест что get_event_emitter возвращает синглтон."""
        from app.events import get_event_emitter

        emitter1 = get_event_emitter()
        emitter2 = get_event_emitter()

        assert emitter1 is emitter2


class TestSkipLlmCall:
    """Тесты для skip_llm_call декоратора."""

    @pytest.mark.asyncio
    async def test_skip_when_llm_disabled(self):
        """Тест пропуска вызова когда LLM отключён."""
        from app.utils.llm import skip_llm_call

        with patch("app.utils.llm.get_settings") as mock_settings:
            mock_settings.return_value.llm_enabled = False

            @skip_llm_call(default_return=[])
            async def test_func():
                raise AssertionError("LLM should not be called")

            result = await test_func()
            assert result == []

    @pytest.mark.asyncio
    async def test_call_when_llm_enabled(self):
        """Тест вызова когда LLM включён."""
        from app.utils.llm import skip_llm_call

        with patch("app.utils.llm.get_settings") as mock_settings:
            mock_settings.return_value.llm_enabled = True

            @skip_llm_call(default_return=[])
            async def test_func():
                return [1, 2, 3]

            result = await test_func()
            assert result == [1, 2, 3]

    @pytest.mark.asyncio
    async def test_skip_with_none_default(self):
        """Тест пропуска с None по умолчанию."""
        from app.utils.llm import skip_llm_call

        with patch("app.utils.llm.get_settings") as mock_settings:
            mock_settings.return_value.llm_enabled = False

            @skip_llm_call()
            async def test_func():
                raise AssertionError("Should not be called")

            result = await test_func()
            assert result is None

    @pytest.mark.asyncio
    async def test_skip_with_dict_default(self):
        """Тест пропуска со словарём по умолчанию."""
        from app.utils.llm import skip_llm_call

        with patch("app.utils.llm.get_settings") as mock_settings:
            mock_settings.return_value.llm_enabled = False

            default_value = {"key": "value"}

            @skip_llm_call(default_return=default_value)
            async def test_func():
                raise AssertionError("Should not be called")

            result = await test_func()
            assert result == {"key": "value"}

    @pytest.mark.asyncio
    async def test_skip_preserves_function_signature(self):
        """Тест что декоратор сохраняет сигнатуру функции."""
        from app.utils.llm import skip_llm_call

        @skip_llm_call(default_return=[])
        async def test_func(a: int, b: str = "default") -> list:
            return [a, b]

        assert test_func.__name__ == "test_func"

    def test_is_llm_enabled_true(self):
        """Тест is_llm_enabled когда включён."""
        with patch("app.utils.llm.get_settings") as mock_settings:
            mock_settings.return_value.llm_enabled = True

            from app.utils.llm import is_llm_enabled

            assert is_llm_enabled() is True

    def test_is_llm_enabled_false(self):
        """Тест is_llm_enabled когда выключен."""
        with patch("app.utils.llm.get_settings") as mock_settings:
            mock_settings.return_value.llm_enabled = False

            from app.utils.llm import is_llm_enabled

            assert is_llm_enabled() is False


@pytest.mark.skip(reason="BatchStatsRepository удалён - используется FeedbackBatchRepository")
class TestBatchStatsRepository:
    """Тесты для BatchStatsRepository."""
