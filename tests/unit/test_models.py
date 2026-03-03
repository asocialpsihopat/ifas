import pytest
from datetime import datetime

from app.db.models import RawFeedback, Chunk


class TestRawFeedbackModel:
    def test_create_raw_feedback(self):
        feedback = RawFeedback(
            year=2025,
            age="18—24",
            job_field="IT",
            position="Руководитель",
            answers={"question1": "answer1"},
        )
        
        assert feedback.year == 2025
        assert feedback.age == "18—24"
        assert feedback.job_field == "IT"
        assert feedback.position == "Руководитель"
        assert feedback.answers == {"question1": "answer1"}

    def test_default_values(self):
        feedback = RawFeedback(
            year=2025,
            answers={}
        )
        
        assert feedback.age is None
        assert feedback.job_field is None
        assert feedback.position is None


class TestChunkModel:
    def test_create_chunk(self):
        chunk = Chunk(
            raw_feedback_id=1,
            text="Test text",
            embedding=[0.1, 0.2, 0.3],
            sentiment="positive",
            topics=["topic1", "topic2"],
            chunk_type="praise",
            chunk_metadata={"year": 2025, "age": "18—24"},
        )
        
        assert chunk.raw_feedback_id == 1
        assert chunk.text == "Test text"
        assert chunk.embedding == [0.1, 0.2, 0.3]
        assert chunk.sentiment == "positive"
        assert chunk.topics == ["topic1", "topic2"]
        assert chunk.chunk_type == "praise"
        assert chunk.chunk_metadata == {"year": 2025, "age": "18—24"}

    def test_default_values(self):
        chunk = Chunk(
            raw_feedback_id=1,
            text="Test",
            sentiment="neutral",
            topics=[],
            chunk_type="general",
            chunk_metadata={}
        )
        
        assert chunk.sentiment == "neutral"
        assert chunk.topics == []
        assert chunk.chunk_type == "general"
        assert chunk.chunk_metadata == {}

    def test_sentiment_values(self):
        for sentiment in ["positive", "neutral", "negative"]:
            chunk = Chunk(
                raw_feedback_id=1,
                text="Test",
                sentiment=sentiment,
            )
            assert chunk.sentiment == sentiment

    def test_chunk_type_values(self):
        for chunk_type in ["problem", "praise", "idea", "philosophy", "general"]:
            chunk = Chunk(
                raw_feedback_id=1,
                text="Test",
                chunk_type=chunk_type,
            )
            assert chunk.chunk_type == chunk_type
