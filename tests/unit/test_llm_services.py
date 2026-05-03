from unittest.mock import AsyncMock

import pytest

from app.db.dto import AnswerTexts, FeedbackInput
from app.llm.base import (
    AnswerDetail,
    ChatResult,
    ChunkResult,
    EmbeddingResult,
    FeedbackResult,
    FeedbackSummary,
    LLMProvider,
)


class MockLLMProvider(LLMProvider):
    def __init__(self):
        pass

    async def chat(self, messages, system_prompt=None, temperature=0.7):
        return ChatResult(
            content='[{"text": "Test chunk", "sentiment": 0.5}]',
            model="mock",
            usage={"prompt_tokens": 10, "completion_tokens": 20, "total_tokens": 30},
        )

    async def embed(self, text: str) -> EmbeddingResult:
        return EmbeddingResult(embedding=[0.1, 0.2, 0.3], model="mock")

    async def embed_batch(self, texts: list[str]) -> list[EmbeddingResult]:
        return [EmbeddingResult(embedding=[0.1, 0.2, 0.3], model="mock") for _ in texts]

    async def analyze_feedbacks(
        self,
        feedbacks: list[dict],
        system_prompt: str,
        user_template: str,
        **kwargs,
    ) -> list[FeedbackResult]:
        return self._get_mock_results()

    async def execute_prompt(
        self, prompt, stage=None, **kwargs
    ) -> tuple[list[FeedbackResult], list[int], dict | None, str | None]:
        return self._get_mock_results(), [], None, None

    def _get_mock_results(self) -> list[FeedbackResult]:
        return [
            FeedbackResult(
                feedback_id=1,
                chunks=[
                    ChunkResult(
                        chunk_id="p1",
                        text="Test chunk",
                        sentiment=0.5,
                        chunk_type="praise",
                    )
                ],
                answers_details={
                    "praise": AnswerDetail(
                        chunk_type="praise",
                        headline="Отличный опыт",
                        sentiment=0.5,
                        is_detailed=True,
                    )
                },
                feedback_summary=FeedbackSummary(
                    overall_sentiment=0.5,
                    headline="Хороший отзыв",
                    is_detailed=True,
                    writing_style="описательный",
                ),
            )
        ]


class TestChunkingService:
    @pytest.mark.asyncio
    async def test_analyze_feedbacks_batch(self):
        """Тест: batch-анализ отзывов."""
        from app.services.chunking import ChunkingService

        service = ChunkingService(provider=MockLLMProvider())
        feedbacks = [
            FeedbackInput(
                feedback_id=1,
                year=2024,
                answers=AnswerTexts(
                    praise="Отличная атмосфера!",
                    problem="Не хватило воды",
                ),
            )
        ]
        results, failed_ids, usage, reasoning_text = await service.analyze_feedbacks_batch(
            feedbacks
        )

        assert len(results) > 0
        assert results[0].feedback_id == 1
        assert len(results[0].chunks) > 0
        assert results[0].chunks[0].text == "Test chunk"
        assert failed_ids == []
        assert usage is None
        assert reasoning_text is None

    @pytest.mark.asyncio
    async def test_extract_chunks_from_results(self):
        """Тест: извлечение чанков из результатов."""
        from app.services.chunking import ChunkingService

        service = ChunkingService(provider=MockLLMProvider())
        feedbacks = [
            FeedbackInput(
                feedback_id=1,
                year=2024,
                answers=AnswerTexts(praise="Отлично!"),
            )
        ]
        results, _, _, _ = await service.analyze_feedbacks_batch(feedbacks)
        chunks = service.extract_chunks_from_results(results)

        assert 1 in chunks
        assert chunks[1][0].text == "Test chunk"

    @pytest.mark.asyncio
    async def test_extract_summaries_from_results(self):
        """Тест: извлечение сводок из результатов."""
        from app.services.chunking import ChunkingService

        service = ChunkingService(provider=MockLLMProvider())
        feedbacks = [
            FeedbackInput(
                feedback_id=1,
                year=2024,
                answers=AnswerTexts(praise="Отлично!"),
            )
        ]
        results, _, _, _ = await service.analyze_feedbacks_batch(feedbacks)
        summaries = service.extract_summaries_from_results(results)

        assert 1 in summaries
        assert summaries[1].overall_sentiment == 0.5
        assert summaries[1].headline == "Хороший отзыв"

    @pytest.mark.asyncio
    async def test_calculate_response_length(self):
        """Тест: вычисление длины ответов."""
        from app.services.chunking import ChunkingService

        service = ChunkingService(provider=MockLLMProvider())
        answers = {"praise": "Отлично", "problem": "Плохо"}
        length = service.calculate_response_length(answers)

        assert length == 12  # len("Отлично") + len("Плохо")


class TestEmbeddingService:
    @pytest.mark.asyncio
    async def test_embed_text(self):
        from app.services.chunking import EmbeddingService

        service = EmbeddingService(provider=MockLLMProvider())
        embedding = await service.embed_text("test text")

        assert embedding == [0.1, 0.2, 0.3]

    @pytest.mark.asyncio
    async def test_embed_texts_with_chunk_data(self):
        """Тест: embed_texts принимает list[ChunkData]."""
        from unittest.mock import AsyncMock, patch

        from app.db.repositories.chunk_topic_repository import ChunkTopicRepository
        from app.services.chunking import ChunkData, EmbeddingService

        service = EmbeddingService(provider=MockLLMProvider())
        chunks_data: list[ChunkData] = [
            {"text": "text1", "chunk_type": "praise", "chunk_id": 1},
            {"text": "text2", "chunk_type": "problem", "chunk_id": 2},
        ]

        with patch.object(
            ChunkTopicRepository, "get_by_chunk_id", new_callable=AsyncMock
        ) as mock_get:
            mock_get.return_value = ["тема1"]
            embeddings = await service.embed_texts(chunks_data, session=AsyncMock())

        assert len(embeddings) == 2
        assert embeddings[0] == [0.1, 0.2, 0.3]

    @pytest.mark.asyncio
    async def test_embed_empty_list(self):
        from unittest.mock import AsyncMock, patch

        from app.db.repositories.chunk_topic_repository import ChunkTopicRepository
        from app.services.chunking import EmbeddingService

        service = EmbeddingService(provider=MockLLMProvider())

        with patch.object(
            ChunkTopicRepository, "get_by_chunk_id", new_callable=AsyncMock
        ) as mock_get:
            mock_get.return_value = []
            embeddings = await service.embed_texts([], session=AsyncMock())

        assert embeddings == []


class TestRagService:
    @pytest.mark.asyncio
    async def test_answer_question(self):
        """Тест: проверяем что RAG возвращает ответ."""
        from app.db.models import Chunk
        from app.services.rag import RagService

        mock_provider = MockLLMProvider()

        test_chunks = [
            Chunk(
                id=1,
                feedback_id=1,
                text="Test feedback text",
                sentiment=0.5,
                chunk_type="praise",
            )
        ]

        service = RagService(provider=mock_provider)
        service._search_chunks_with_retry = AsyncMock(return_value=test_chunks)

        result, chunk_ids = await service.answer_question(
            question="Что понравилось?", conversation_history=[]
        )

        assert isinstance(result, str)
        assert len(result) > 0
        assert isinstance(chunk_ids, list)

    @pytest.mark.asyncio
    async def test_answer_question_no_chunks(self):
        """Тест: чанки не найдены - возвращается сообщение о недостаточности данных."""
        from app.services.rag import RagService

        mock_provider = MockLLMProvider()
        service = RagService(provider=mock_provider)
        service._search_chunks_with_retry = AsyncMock(return_value=[])
        service._rag_settings = {
            "top_k": 10,
            "conversation_history_limit": 5,
            "insufficient_data_message": "Извините, у меня недостаточно данных для ответа.",
        }

        result, chunk_ids = await service.answer_question(
            question="Что понравилось?", conversation_history=[]
        )

        assert isinstance(result, str)
        assert "недостаточно" in result.lower()
        assert chunk_ids == []

    @pytest.mark.asyncio
    async def test_answer_question_with_history(self):
        """Тест: проверяем что история учитывается в запросе."""
        from app.db.models import Chunk
        from app.services.rag import RagService

        mock_provider = MockLLMProvider()

        test_chunks = [
            Chunk(
                id=1,
                feedback_id=1,
                text="Test feedback text",
                sentiment=0.5,
                chunk_type="praise",
            )
        ]

        service = RagService(provider=mock_provider)
        service._search_chunks_with_retry = AsyncMock(return_value=test_chunks)

        history = [("Предыдущий вопрос", "Предыдущий ответ")]

        result, chunk_ids = await service.answer_question(
            question="Что ещё понравилось?", conversation_history=history
        )

        assert len(chunk_ids) > 0

    async def test_resolve_stage_settings_with_provider(self):
        """Тест: resolve_stage_settings возвращает настройки с provider."""
        from unittest.mock import MagicMock, patch

        from app.core.config import get_app_settings

        mock_settings = MagicMock()
        # Setup nested structure properly
        mock_llm = MagicMock()
        mock_stage1 = MagicMock()
        mock_stage1.model = "deepseek/deepseek-v4-flash"
        mock_stage1.provider = "deepseek"
        mock_stage1.temperature = 0.3
        mock_llm.stage1 = mock_stage1
        mock_llm.stage2 = MagicMock()
        mock_llm.stage2.provider = "deepseek"
        mock_llm.stage2.temperature = 0.5
        mock_settings.llm = mock_llm

        with patch.object(get_app_settings, "__call__", return_value=mock_settings):
            from app.llm.deepseek.chat_executor import resolve_stage_settings

            settings = resolve_stage_settings(
                stage="stage1", model="deepseek/deepseek-v4-flash", provider="deepseek"
            )
            assert settings["provider"] == "deepseek"

            settings2 = resolve_stage_settings(
                stage="stage2", model="deepseek/deepseek-v4-flash", provider="anthropic"
            )
            assert settings2["provider"] == "anthropic"
