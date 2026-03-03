import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from app.llm.base import LLMProvider, ChunkResult, EmbeddingResult, ChatMessage, ChatResult


class MockLLMProvider(LLMProvider):
    def __init__(self):
        pass

    async def chat(self, messages, system_prompt=None, temperature=0.7):
        return ChatResult(
            content='[{"text": "Test chunk", "sentiment": "positive", "topics": ["test"], "type": "praise"}]',
            model="mock",
            usage={"prompt_tokens": 10, "completion_tokens": 20, "total_tokens": 30}
        )

    async def embed(self, text: str) -> EmbeddingResult:
        return EmbeddingResult(embedding=[0.1, 0.2, 0.3], model="mock")

    async def embed_batch(self, texts: list[str]) -> list[EmbeddingResult]:
        return [EmbeddingResult(embedding=[0.1, 0.2, 0.3], model="mock") for _ in texts]

    async def parse_chunks(self, answer: str, question: str, system_prompt: str, user_template: str) -> list[ChunkResult]:
        return [
            ChunkResult(
                text="Test chunk",
                sentiment="positive",
                topics=["test"],
                chunk_type="praise"
            )
        ]

    async def parse_philosophy(self, answer: str, system_prompt: str, user_template: str) -> list[ChunkResult]:
        return [
            ChunkResult(
                text="Freedom and self-expression",
                sentiment="positive",
                topics=["freedom", "creativity"],
                chunk_type="philosophy"
            )
        ]


class TestChunkingService:
    @pytest.mark.asyncio
    async def test_chunk_answer(self):
        from app.services.chunking import ChunkingService
        
        service = ChunkingService(provider=MockLLMProvider())
        chunks = await service.chunk_answer(
            answer="Все было круто! Особенно понравилась атмосфера.",
            question="Что вам понравилось?"
        )
        
        assert len(chunks) > 0
        assert chunks[0].text == "Test chunk"
        assert chunks[0].sentiment == "positive"
        assert chunks[0].chunk_type == "praise"

    @pytest.mark.asyncio
    async def test_chunk_answer_empty(self):
        from app.services.chunking import ChunkingService
        
        service = ChunkingService(provider=MockLLMProvider())
        chunks = await service.chunk_answer(answer="", question="test")
        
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
    @patch('app.services.rag.async_session_maker')
    async def test_answer_question(self, mock_session_maker):
        from app.services.rag import RagService
        from app.db.models import Chunk
        
        mock_session = AsyncMock()
        mock_chunk_repo = AsyncMock()
        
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
        mock_chunk_repo.search_by_embedding = AsyncMock(return_value=test_chunks)
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=None)
        mock_session.__aenter__.return_value = mock_session
        mock_session.execute = AsyncMock()
        
        mock_session_maker.return_value = mock_session
        
        with patch.object(mock_session, '__aenter__', new_callable=AsyncMock) as mock_enter:
            mock_enter.return_value = mock_session
            
            class ChunkRepo:
                async def search_by_embedding(self, embedding, top_k):
                    return test_chunks
            
            mock_session.chunk_repo = ChunkRepo()
            
            service = RagService(provider=MockLLMProvider())
            
            with patch('app.services.rag.ChunkRepository') as MockRepo:
                MockRepo.return_value = ChunkRepo()
                
                result, chunk_ids = await service.answer_question(
                    question="Что понравилось?",
                    conversation_history=[]
                )
                
                assert isinstance(result, str)
                assert isinstance(chunk_ids, list)
