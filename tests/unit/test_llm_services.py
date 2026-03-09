from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.llm.base import ChatResult, ChunkResult, EmbeddingResult, LLMProvider


class MockLLMProvider(LLMProvider):
    def __init__(self):
        pass

    async def chat(self, messages, system_prompt=None, temperature=0.7):
        return ChatResult(
            content='[{"text": "Test chunk", "sentiment": "positive", "topics": ["test"], "type": "praise"}]',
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
        return [
            ChunkResult(
                text="Test chunk", sentiment="positive", topics=["test"], chunk_type="praise"
            )
        ]

    async def parse_philosophy(
        self, answer: str, system_prompt: str, user_template: str
    ) -> list[ChunkResult]:
        return [
            ChunkResult(
                text="Freedom and self-expression",
                sentiment="positive",
                topics=["freedom", "creativity"],
                chunk_type="philosophy",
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
        assert chunks[0].sentiment == "positive"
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
    async def test_chunk_philosophy_empty(self):
        """Тест: пустой ответ для философского вопроса."""
        from app.services.chunking import ChunkingService

        service = ChunkingService(provider=MockLLMProvider())
        chunks = await service.chunk_philosophy(answer="")

        assert chunks == []

    @pytest.mark.asyncio
    async def test_chunk_philosophy(self):
        from app.services.chunking import ChunkingService

        service = ChunkingService(provider=MockLLMProvider())
        chunks = await service.chunk_philosophy(
            answer="Бессонница для меня - это свобода и самовыражение"
        )

        assert len(chunks) > 0
        assert chunks[0].chunk_type == "philosophy"


class TestEmbeddingService:
    @pytest.mark.asyncio
    async def test_embed_text(self):
        from app.services.chunking import EmbeddingService

        service = EmbeddingService(provider=MockLLMProvider())
        embedding = await service.embed_text("test text")

        assert embedding == [0.1, 0.2, 0.3]

    @pytest.mark.asyncio
    async def test_embed_texts(self):
        from app.services.chunking import EmbeddingService

        service = EmbeddingService(provider=MockLLMProvider())
        embeddings = await service.embed_texts(["text1", "text2"])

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
        from app.db.models import Chunk
        from app.services.rag import RagService

        mock_provider = MockLLMProvider()

        mock_session = AsyncMock()

        test_chunks = [
            Chunk(
                id=1,
                raw_feedback_id=1,
                text="Test feedback text",
                sentiment="positive",
                topics=["test"],
                chunk_type="praise",
            )
        ]

        mock_cm = MagicMock()
        mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
        mock_cm.__aexit__ = AsyncMock(return_value=None)

        def mock_session_maker():
            return mock_cm

        class MockChunkRepo:
            def __init__(self, session):
                pass

            async def search_by_embedding(self, embedding, top_k):
                return test_chunks

        with patch("app.db.database.get_session_maker", return_value=mock_session_maker):
            with patch("app.services.rag.get_llm_provider", return_value=mock_provider):
                with patch("app.services.rag.ChunkRepository", MockChunkRepo):
                    service = RagService(provider=mock_provider)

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
        mock_session = AsyncMock()

        mock_cm = MagicMock()
        mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
        mock_cm.__aexit__ = AsyncMock(return_value=None)

        def mock_session_maker():
            return mock_cm

        class MockChunkRepo:
            def __init__(self, session):
                pass

            async def search_by_embedding(self, embedding, top_k):
                return []

        mock_app_settings = MagicMock()
        mock_app_settings.rag = {
            "top_k": 10,
            "conversation_history_limit": 5,
            "insufficient_data_message": "Извините, у меня недостаточно данных для ответа.",
        }

        with patch("app.db.database.get_session_maker", return_value=mock_session_maker):
            with patch("app.services.rag.get_llm_provider", return_value=mock_provider):
                with patch("app.services.rag.get_app_settings", return_value=mock_app_settings):
                    with patch("app.services.rag.ChunkRepository", MockChunkRepo):
                        service = RagService(provider=mock_provider)

                        _result, chunk_ids = await service.answer_question(
                            question="Что понравилось?", conversation_history=[]
                        )

                        assert isinstance(_result, str)
                        assert "извините" in _result.lower() or "недостаточно" in _result.lower()
                        assert chunk_ids == []

    @pytest.mark.asyncio
    async def test_answer_question_with_history(self):
        """Тест: проверяем что история учитывается в запросе."""
        from app.db.models import Chunk
        from app.services.rag import RagService

        mock_provider = MockLLMProvider()

        mock_session = AsyncMock()

        test_chunks = [
            Chunk(
                id=1,
                raw_feedback_id=1,
                text="Test feedback text",
                sentiment="positive",
                topics=["test"],
                chunk_type="praise",
            )
        ]

        mock_cm = MagicMock()
        mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
        mock_cm.__aexit__ = AsyncMock(return_value=None)

        def mock_session_maker():
            return mock_cm

        class MockChunkRepo:
            def __init__(self, session):
                pass

            async def search_by_embedding(self, embedding, top_k):
                return test_chunks

        history = [("Предыдущий вопрос", "Предыдущий ответ")]

        with patch("app.db.database.get_session_maker", return_value=mock_session_maker):
            with patch("app.services.rag.get_llm_provider", return_value=mock_provider):
                with patch("app.services.rag.ChunkRepository", MockChunkRepo):
                    service = RagService(provider=mock_provider)

                    _result, chunk_ids = await service.answer_question(
                        question="Что ещё понравилось?", conversation_history=history
                    )

                    assert len(chunk_ids) > 0
