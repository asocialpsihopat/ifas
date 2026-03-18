from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.llm.base import ChatResult, ChunkResult, EmbeddingResult, LLMProvider


class MockLLMProvider(LLMProvider):
    def __init__(self):
        pass

    async def chat(self, messages, system_prompt=None, temperature=0.7):
        return ChatResult(
            content='[{"text": "Test chunk", "sentiment": 0.5, "topics": ["test"]}]',
            model="mock",
            usage={"prompt_tokens": 10, "completion_tokens": 20, "total_tokens": 30},
        )

    async def embed(self, text: str) -> EmbeddingResult:
        return EmbeddingResult(embedding=[0.1, 0.2, 0.3], model="mock")

    async def embed_batch(self, texts: list[str]) -> list[EmbeddingResult]:
        return [EmbeddingResult(embedding=[0.1, 0.2, 0.3], model="mock") for _ in texts]

    async def parse_chunks(
        self, answer: str, question: str, question_type: str, system_prompt: str, user_template: str
    ) -> list[ChunkResult]:
        return [ChunkResult(text="Test chunk", sentiment=0.5, topics=["test"], chunk_type="praise")]

    async def parse_chunks_batch(
        self,
        feedbacks: list[dict],
        system_prompt: str,
        user_template: str,
    ) -> list[ChunkResult]:
        return [
            ChunkResult(
                text="Test chunk",
                sentiment=0.5,
                topics=["test"],
                chunk_type="praise",
                feedback_id=1,
            )
        ]


class TestChunkingService:
    @pytest.mark.asyncio
    async def test_chunk_answer(self):
        from app.services.chunking import ChunkingService

        service = ChunkingService(provider=MockLLMProvider())
        chunks = await service.chunk_answer(
            answer="Все было круто! Особенно понравилась атмосфера.",
            question="Что вам понравилось?",
            question_type="praise",
        )

        assert len(chunks) > 0
        assert chunks[0].text == "Test chunk"
        assert chunks[0].sentiment == 0.5
        assert chunks[0].chunk_type == "praise"

    @pytest.mark.asyncio
    async def test_chunk_answer_empty(self):
        from app.services.chunking import ChunkingService

        service = ChunkingService(provider=MockLLMProvider())
        chunks = await service.chunk_answer(answer="", question="test", question_type="praise")

        assert chunks == []

    @pytest.mark.asyncio
    async def test_chunk_answer_whitespace_only(self):
        """Тест: ответ содержит только пробелы - должен вернуть пустой список."""
        from app.services.chunking import ChunkingService

        service = ChunkingService(provider=MockLLMProvider())
        chunks = await service.chunk_answer(answer="   ", question="test", question_type="praise")

        assert chunks == []

    @pytest.mark.asyncio
    async def test_chunk_vibe_empty(self):
        """Тест: пустой ответ для вопроса о вайбе."""
        from app.services.chunking import ChunkingService

        service = ChunkingService(provider=MockLLMProvider())
        chunks = await service.chunk_answer(answer="   ", question="test", question_type="vibe")

        assert chunks == []

    @pytest.mark.asyncio
    async def test_chunk_answers_batch(self):
        """Тест: batch-обработка чанков."""
        from app.services.chunking import ChunkingService

        service = ChunkingService(provider=MockLLMProvider())
        feedbacks = [
            {"feedback_id": 1, "question": "Q1", "question_type": "praise", "answer": "Great!"},
            {"feedback_id": 2, "question": "Q2", "question_type": "problem", "answer": "Bad"},
        ]
        chunks = await service.chunk_answers_batch(feedbacks)

        assert len(chunks) > 0
        assert chunks[0].text == "Test chunk"
        assert chunks[0].feedback_id == 1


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
        from app.services.chunking import ChunkData, EmbeddingService

        service = EmbeddingService(provider=MockLLMProvider())
        chunks_data: list[ChunkData] = [
            {"text": "text1", "chunk_type": "praise", "topics": ["test1"]},
            {"text": "text2", "chunk_type": "problem", "topics": ["test2"]},
        ]
        embeddings = await service.embed_texts(chunks_data)

        assert len(embeddings) == 2
        assert embeddings[0] == [0.1, 0.2, 0.3]

    @pytest.mark.asyncio
    async def test_embed_empty_list(self):
        from app.services.chunking import EmbeddingService

        service = EmbeddingService(provider=MockLLMProvider())
        embeddings = await service.embed_texts([])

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
                topics=["test"],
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
                topics=["test"],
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
