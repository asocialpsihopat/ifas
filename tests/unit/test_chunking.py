"""Tests for chunking service module."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.llm.base import AnswerDetail, ChunkResult, FeedbackSummary


class TestChunkingService:
    """Tests for ChunkingService."""

    @pytest.mark.asyncio
    async def test_analyze_feedbacks_batch_success(self):
        """Тест успешного анализа отзывов."""
        mock_result = MagicMock()
        mock_result.feedback_id = 1
        mock_result.chunks = [
            ChunkResult(
                chunk_id="p1",
                text="Great vibe",
                sentiment=0.8,
                topics=["атмосфера"],
                chunk_type="praise",
                related_chunk_ids=["s1"],
                confidence=0.7,
            )
        ]
        mock_result.answers_details = {
            "vibe": AnswerDetail(
                chunk_type="vibe",
                headline="Amazing atmosphere",
                sentiment=0.8,
                is_detailed=True,
                detailed_topics=["атмосфера"],
            )
        }
        mock_result.feedback_summary = FeedbackSummary(
            overall_sentiment=0.7,
            headline="Great festival",
            is_detailed=True,
            main_topics=["атмосфера"],
            writing_style="восторженный",
            detailed_topics_overall=["атмосфера", "музыка"],
        )

        mock_provider = AsyncMock()
        mock_provider.execute_prompt = AsyncMock(return_value=[mock_result])

        from app.services.chunking import ChunkingService

        service = ChunkingService(provider=mock_provider)

        with patch.object(
            service,
            "_load_prompts",
            return_value={"chunking_feedback": {"system": "test", "user_template": "test"}},
        ):
            feedbacks = [
                {
                    "source_feedback_id": 1,
                    "feedback_id": 1,
                    "year": 2025,
                    "age": "18-24",
                    "occupation": "IT",
                    "answers": {"vibe": "Amazing!", "praise": "Great!"},
                    "question_texts": {"vibe": "What is Besonnica?", "praise": "What was great?"},
                }
            ]
            result = await service.analyze_feedbacks_batch(feedbacks)

        assert len(result) == 1
        assert result[0].feedback_id == 1
        assert len(result[0].chunks) == 1
        mock_provider.execute_prompt.assert_called_once()

    @pytest.mark.asyncio
    async def test_analyze_feedbacks_batch_empty(self):
        """Тест пустого списка отзывов."""
        mock_provider = AsyncMock()

        from app.services.chunking import ChunkingService

        service = ChunkingService(provider=mock_provider)

        with patch.object(service, "_load_prompts", return_value={}):
            result = await service.analyze_feedbacks_batch([])

        assert result == []
        mock_provider.execute_prompt.assert_not_called()

    @pytest.mark.asyncio
    async def test_extract_chunks_from_results(self):
        """Тест извлечения чанков из результатов."""
        from app.services.chunking import ChunkingService

        mock_result = MagicMock()
        mock_result.feedback_id = 1
        mock_result.chunks = [
            ChunkResult(
                chunk_id="p1",
                text="Test",
                sentiment=0.5,
                topics=["test"],
                chunk_type="praise",
            )
        ]

        service = ChunkingService()
        chunks = service.extract_chunks_from_results([mock_result])

        assert 1 in chunks
        assert len(chunks[1]) == 1

    @pytest.mark.asyncio
    async def test_calculate_response_length(self):
        """Тест вычисления длины ответа."""
        from app.services.chunking import ChunkingService

        service = ChunkingService()
        answers = {"vibe": "Hello", "praise": "World!"}

        length = service.calculate_response_length(answers)

        assert length == len("Hello") + len("World!")

    @pytest.mark.asyncio
    async def test_calculate_response_length_empty(self):
        """Тест вычисления длины для пустых ответов."""
        from app.services.chunking import ChunkingService

        service = ChunkingService()
        length = service.calculate_response_length({})

        assert length == 0

    @pytest.mark.asyncio
    async def test_build_chunk_relations(self):
        """Тест построения связей между чанками."""
        from app.services.chunking import ChunkingService

        mock_result = MagicMock()
        mock_result.chunks = [
            ChunkResult(
                chunk_id="p1",
                text="Problem with queues",
                sentiment=-0.5,
                topics=["очереди"],
                chunk_type="problem",
                related_chunk_ids=["s1"],
                confidence=0.8,
            ),
            ChunkResult(
                chunk_id="s1",
                text="Solution: better organization",
                sentiment=0.3,
                topics=["организация"],
                chunk_type="solution",
                related_chunk_ids=[],
                confidence=1.0,
            ),
        ]

        service = ChunkingService()
        relations = service.build_chunk_relations(mock_result)

        assert len(relations) == 1
        assert relations[0] == ("p1", "s1", 0.8)

    def test_get_stage_config_stage2(self):
        """Тест получения конфигурации для stage2."""
        from app.services.chunking import ChunkingService

        prompts = {
            "chunking_stage1": {"system": "stage1", "user_template": "stage1"},
            "chunking_stage2": {"system": "stage2", "user_template": "stage2"},
        }

        with patch("app.services.chunking.ChunkingService._load_prompts", return_value=prompts):
            service = ChunkingService()
            config = service._get_stage_config("stage2")

        assert config == {"system": "stage2", "user_template": "stage2"}

    def test_get_stage_config_stage1_fallback(self):
        """Тест fallback на stage1 конфигурацию."""
        from app.services.chunking import ChunkingService

        prompts = {
            "chunking_stage1": {"system": "stage1", "user_template": "stage1"},
        }

        with patch("app.services.chunking.ChunkingService._load_prompts", return_value=prompts):
            service = ChunkingService()
            config = service._get_stage_config("stage1")

        assert config == {"system": "stage1", "user_template": "stage1"}

    def test_get_stage_config_chunking_feedback_fallback(self):
        """Тест fallback на chunking_feedback."""
        from app.services.chunking import ChunkingService

        prompts = {
            "chunking_feedback": {"system": "feedback", "user_template": "feedback"},
        }

        with patch("app.services.chunking.ChunkingService._load_prompts", return_value=prompts):
            service = ChunkingService()
            config = service._get_stage_config("stage1")

        assert config == {"system": "feedback", "user_template": "feedback"}

    def test_get_stage_config_chunking_fallback(self):
        """Тест fallback на chunking."""
        from app.services.chunking import ChunkingService

        prompts = {
            "chunking": {"system": "default", "user_template": "default"},
        }

        with patch("app.services.chunking.ChunkingService._load_prompts", return_value=prompts):
            service = ChunkingService()
            config = service._get_stage_config("unknown")

        assert config == {"system": "default", "user_template": "default"}

    def test_get_stage_config_empty_prompts(self):
        """Тест с пустыми промптами."""
        from app.services.chunking import ChunkingService

        with patch("app.services.chunking.ChunkingService._load_prompts", return_value={}):
            service = ChunkingService()
            config = service._get_stage_config("stage1")

        assert config == {}

    def test_build_batch_prompt_stage1(self):
        """Тест построения промпта для stage1."""
        from app.services.chunking import ChunkingService

        feedbacks = [
            {
                "feedback_id": 1,
                "year": 2025,
                "answers": {
                    "vibe": "Test",
                    "praise": "",
                    "problem": "",
                    "solution": "",
                    "proposal": "",
                },
            }
        ]

        prompts = {
            "common": {"preamble": "Test preamble"},
            "chunking_stage1": {
                "system": "Analyze {common_preamble}",
                "user_template": "Process {feedbacks}",
            },
        }

        with patch("app.services.chunking.ChunkingService._load_prompts", return_value=prompts):
            service = ChunkingService()
            llm_prompt = service.build_batch_prompt(feedbacks, "stage1")

        assert llm_prompt.messages is not None
        assert llm_prompt.metadata["stage"] == "stage1"
        assert llm_prompt.metadata["feedback_count"] == 1

    def test_build_batch_prompt_stage2(self):
        """Тест построения промпта для stage2."""
        from app.services.chunking import ChunkingService

        feedbacks = [
            {
                "feedback_id": 1,
                "year": 2025,
                "answers": {
                    "vibe": "Test",
                    "praise": "",
                    "problem": "",
                    "solution": "",
                    "proposal": "",
                },
                "answers_basics": {"vibe": {"sentiment": 0.8, "is_detailed": True}},
            }
        ]

        prompts = {
            "common": {"preamble": "Common"},
            "chunking_stage1": {"system": "s1", "user_template": "t1"},
            "chunking_stage2": {
                "system": "Analyze detailed",
                "user_template": "Process {feedbacks}",
            },
        }

        with patch("app.services.chunking.ChunkingService._load_prompts", return_value=prompts):
            service = ChunkingService()
            llm_prompt = service.build_batch_prompt(feedbacks, "stage2")

        assert llm_prompt.metadata["stage"] == "stage2"

    @pytest.mark.asyncio
    async def test_execute_prompt_success(self):
        """Тест выполнения промпта."""
        from app.services.chunking import ChunkingService
        from app.services.prompt_builder import LlmPrompt

        mock_provider = AsyncMock()
        mock_results = [MagicMock(feedback_id=1)]
        mock_provider.execute_prompt = AsyncMock(return_value=mock_results)

        service = ChunkingService(provider=mock_provider)

        prompt = LlmPrompt(
            messages=[{"role": "user", "content": "test"}],
            tool_schema={"type": "function"},
            metadata={"stage": "stage1", "feedback_ids": [1]},
        )

        result = await service.execute_prompt(prompt)

        assert result == mock_results
        mock_provider.execute_prompt.assert_called_once_with(
            prompt=prompt,
            stage="stage1",
            model=None,
            temperature=None,
        )

    @pytest.mark.asyncio
    async def test_execute_prompt_with_custom_model(self):
        """Тест выполнения с кастомной моделью."""
        from app.services.chunking import ChunkingService
        from app.services.prompt_builder import LlmPrompt

        mock_provider = AsyncMock()
        mock_provider.execute_prompt = AsyncMock(return_value=[])

        service = ChunkingService(provider=mock_provider)

        prompt = LlmPrompt(
            messages=[],
            tool_schema=None,
            metadata={"stage": "stage2"},
        )

        await service.execute_prompt(prompt, model="custom/model", temperature=0.5)

        mock_provider.execute_prompt.assert_called_once_with(
            prompt=prompt,
            stage="stage2",
            model="custom/model",
            temperature=0.5,
        )

    def test_extract_answers_basics_from_results(self):
        """Тест извлечения answers_basics из результатов."""
        from app.services.chunking import ChunkingService

        service = ChunkingService()

        mock_result1 = MagicMock()
        mock_result1.feedback_id = 1
        mock_result1.answers_basics = {
            "vibe": {"sentiment": 0.8, "is_detailed": True},
            "praise": {"sentiment": 0.9, "is_detailed": False},
        }

        mock_result2 = MagicMock()
        mock_result2.feedback_id = 2
        mock_result2.answers_basics = {
            "problem": {"sentiment": -0.5, "is_detailed": True},
        }

        results = [mock_result1, mock_result2]
        basics = service.extract_answers_basics_from_results(results)

        assert 1 in basics
        assert basics[1]["vibe"]["sentiment"] == 0.8
        assert 2 in basics
        assert basics[2]["problem"]["sentiment"] == -0.5

    def test_extract_answers_basics_from_results_empty(self):
        """Тест с пустым списком результатов."""
        from app.services.chunking import ChunkingService

        service = ChunkingService()
        basics = service.extract_answers_basics_from_results([])

        assert basics == {}

    def test_inject_common_preamble(self):
        """Тест вставки общей преамбулы."""
        from app.services.chunking import ChunkingService

        prompts = {
            "common": {"preamble": "This is common preamble"},
            "chunking_stage1": {"system": "Start {common_preamble} continue"},
        }

        with patch("app.services.chunking.ChunkingService._load_prompts", return_value=prompts):
            service = ChunkingService()
            result = service._inject_common_preamble(prompts["chunking_stage1"]["system"])

        assert "This is common preamble" in result
        assert "{common_preamble}" not in result

    def test_inject_common_preamble_no_placeholder(self):
        """Тест без плейсхолдера."""
        from app.services.chunking import ChunkingService

        prompts = {"common": {"preamble": "Common"}}

        with patch("app.services.chunking.ChunkingService._load_prompts", return_value=prompts):
            service = ChunkingService()
            result = service._inject_common_preamble("No placeholder here")

        assert result == "No placeholder here"


class TestEmbeddingService:
    """Tests for EmbeddingService."""

    @pytest.mark.asyncio
    async def test_embed_text_success(self):
        """Тест успешного получения эмбеддинга для текста."""
        mock_provider = AsyncMock()
        mock_provider.embed = AsyncMock(return_value=MagicMock(embedding=[0.1, 0.2, 0.3]))

        from app.services.chunking import EmbeddingService

        service = EmbeddingService(provider=mock_provider)

        result = await service.embed_text("Test text")

        assert result == [0.1, 0.2, 0.3]
        mock_provider.embed.assert_called_once_with("Test text")

    @pytest.mark.asyncio
    async def test_embed_texts_success(self):
        """Тест успешного получения эмбеддингов для списка чанков."""
        mock_provider = AsyncMock()
        mock_provider.embed_batch = AsyncMock(
            return_value=[
                MagicMock(embedding=[0.1, 0.2, 0.3]),
                MagicMock(embedding=[0.4, 0.5, 0.6]),
            ]
        )

        from app.services.chunking import ChunkData, EmbeddingService

        service = EmbeddingService(provider=mock_provider)

        chunks: list[ChunkData] = [
            {"text": "Text 1", "chunk_type": "praise", "topics": ["test"]},
            {"text": "Text 2", "chunk_type": "problem", "topics": ["test"]},
        ]
        result = await service.embed_texts(chunks)

        assert result == [[0.1, 0.2, 0.3], [0.4, 0.5, 0.6]]

    @pytest.mark.asyncio
    async def test_embed_texts_empty(self):
        """Тест пустого списка текстов."""
        mock_provider = AsyncMock()

        from app.services.chunking import EmbeddingService

        service = EmbeddingService(provider=mock_provider)

        result = await service.embed_texts([])

        assert result == []
        mock_provider.embed_batch.assert_not_called()
