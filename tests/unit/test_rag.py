"""Tests for RAG service functionality."""

import pytest

from app.services.rag import RagService, sentiment_to_str


class TestSentimentToStr:
    """Tests for sentiment_to_str function."""

    def test_positive_high(self):
        """Test high positive sentiment (>0.5)."""
        assert sentiment_to_str(0.8) == "положительная"
        assert sentiment_to_str(1.0) == "положительная"
        assert sentiment_to_str(0.6) == "положительная"

    def test_negative_high(self):
        """Test high negative sentiment (<-0.5)."""
        assert sentiment_to_str(-0.8) == "отрицательная"
        assert sentiment_to_str(-1.0) == "отрицательная"
        assert sentiment_to_str(-0.6) == "отрицательная"

    def test_neutral(self):
        """Test neutral sentiment (between -0.5 and 0.5)."""
        assert sentiment_to_str(0.0) == "нейтральная"
        assert sentiment_to_str(0.5) == "нейтральная"
        assert sentiment_to_str(-0.5) == "нейтральная"
        assert sentiment_to_str(0.3) == "нейтральная"
        assert sentiment_to_str(-0.3) == "нейтральная"

    def test_string_positive(self):
        """Test positive string values."""
        assert sentiment_to_str("positive") == "положительная"
        assert sentiment_to_str("положительная") == "положительная"

    def test_string_negative(self):
        """Test negative string values."""
        assert sentiment_to_str("negative") == "отрицательная"
        assert sentiment_to_str("отрицательная") == "отрицательная"

    def test_string_neutral(self):
        """Test neutral string values."""
        assert sentiment_to_str("neutral") == "нейтральная"
        assert sentiment_to_str("нейтральная") == "нейтральная"

    def test_unknown_string(self):
        """Test unknown string values should return neutral."""
        assert sentiment_to_str("unknown") == "нейтральная"
        assert sentiment_to_str("") == "нейтральная"
        assert sentiment_to_str("invalid") == "нейтральная"

    def test_none_value(self):
        """Test None value should return neutral."""
        assert sentiment_to_str(None) == "нейтральная"


class TestRagBuildContext:
    """Tests for RAG context building methods."""

    def test_build_context_single_chunk(self):
        """Test building context with single chunk."""
        from unittest.mock import MagicMock

        rag_service = RagService()

        mock_chunk = MagicMock()
        mock_chunk.feedback_id = 123
        mock_chunk.sentiment = 0.8
        mock_chunk.chunk_type = "praise"
        mock_chunk.text = "Отличный фестиваль!"

        context = rag_service._build_context([mock_chunk])

        assert "[1]" in context
        assert "отзыв #123" in context
        assert "положительная" in context
        assert "Отличный фестиваль!" in context

    def test_build_context_multiple_chunks(self):
        """Test building context with multiple chunks."""
        from unittest.mock import MagicMock

        rag_service = RagService()

        mock_chunk1 = MagicMock()
        mock_chunk1.feedback_id = 100
        mock_chunk1.sentiment = 0.9
        mock_chunk1.chunk_type = "praise"
        mock_chunk1.text = "Первый отзыв"

        mock_chunk2 = MagicMock()
        mock_chunk2.feedback_id = 200
        mock_chunk2.sentiment = -0.7
        mock_chunk2.chunk_type = "problem"
        mock_chunk2.text = "Второй отзыв"

        context = rag_service._build_context([mock_chunk1, mock_chunk2])

        assert "[1]" in context
        assert "[2]" in context
        assert "отзыв #100" in context
        assert "отзыв #200" in context
        assert "Первый отзыв" in context
        assert "Второй отзыв" in context
        assert "положительная" in context
        assert "отрицательная" in context

    def test_build_context_empty_list(self):
        """Test building context with empty list."""
        rag_service = RagService()
        context = rag_service._build_context([])
        assert context == ""

    def test_build_context_sentiment_boundaries(self):
        """Test sentiment boundaries in context."""
        from unittest.mock import MagicMock

        rag_service = RagService()

        cases = [
            (0.51, "положительная"),
            (0.5, "нейтральная"),
            (-0.51, "отрицательная"),
            (-0.5, "нейтральная"),
        ]

        for sentiment, expected in cases:
            mock_chunk = MagicMock()
            mock_chunk.feedback_id = 1
            mock_chunk.sentiment = sentiment
            mock_chunk.chunk_type = "general"
            mock_chunk.text = "Test"

            context = rag_service._build_context([mock_chunk])
            assert expected in context, f"Failed for sentiment={sentiment}"


class TestRagBuildHistory:
    """Tests for RAG history building methods."""

    def test_build_history_with_conversation(self):
        """Test building history with conversation."""
        rag_service = RagService()

        history = [
            ("Как прошёл фестиваль?", "Фестиваль прошёл отлично!"),
            ("Что понравилось?", "Понравилась атмосфера"),
        ]

        result = rag_service._build_history(history)

        assert "Вопрос 1:" in result
        assert "Как прошёл фестиваль?" in result
        assert "Ответ 1:" in result
        assert "Фестиваль прошёл отлично!" in result
        assert "Вопрос 2:" in result
        assert "Что понравилось?" in result
        assert "Ответ 2:" in result
        assert "Понравилась атмосфера" in result

    def test_build_history_empty(self):
        """Test building empty history."""
        rag_service = RagService()
        result = rag_service._build_history([])
        assert result == "История пуста."

    def test_build_history_single_pair(self):
        """Test building history with single Q&A pair."""
        rag_service = RagService()

        history = [("Единственный вопрос?", "Единственный ответ.")]
        result = rag_service._build_history(history)

        assert "Вопрос 1:" in result
        assert "Единственный вопрос?" in result
        assert "Ответ 1:" in result
        assert "Единственный ответ." in result
        assert "Вопрос 2" not in result

    def test_build_history_truncation(self):
        """Test that build_history handles long history by limiting."""
        rag_service = RagService()

        history = [(f"Q{i}", f"A{i}") for i in range(10)]

        result = rag_service._build_history(history)

        assert "Вопрос 1:" in result
        assert "Q0" in result
        assert "Ответ 1:" in result
        assert "A0" in result
