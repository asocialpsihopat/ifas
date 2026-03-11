from app.db.models import Chunk, Feedback, RawFeedback


class TestRawFeedbackModel:
    def test_create_raw_feedback(self):
        feedback = RawFeedback(
            year=2025,
            answers={"question1": "answer1"},
        )

        assert feedback.year == 2025
        assert feedback.answers == {"question1": "answer1"}

    def test_default_values(self):
        feedback = RawFeedback(year=2025, answers={})

        assert feedback.answers == {}


class TestFeedbackModel:
    def test_create_feedback(self):
        feedback = Feedback(
            raw_feedback_id=1,
            year=2025,
            age="18—24",
            job_field="IT",
            position="Руководитель",
            first_time=True,
            willing_to_help=False,
        )

        assert feedback.year == 2025
        assert feedback.age == "18—24"
        assert feedback.job_field == "IT"
        assert feedback.position == "Руководитель"
        assert feedback.first_time is True
        assert feedback.willing_to_help is False

    def test_default_values(self):
        feedback = Feedback(raw_feedback_id=1, year=2025)

        assert feedback.age is None
        assert feedback.job_field is None
        assert feedback.position is None
        assert feedback.first_time is None
        assert feedback.willing_to_help is None


class TestChunkModel:
    def test_create_chunk(self):
        chunk = Chunk(
            feedback_id=1,
            text="Test text",
            embedding=[0.1, 0.2, 0.3],
            sentiment=0.8,
            topics=["topic1", "topic2"],
            chunk_type="praise",
        )

        assert chunk.feedback_id == 1
        assert chunk.text == "Test text"
        assert chunk.embedding == [0.1, 0.2, 0.3]
        assert chunk.sentiment == 0.8
        assert chunk.topics == ["topic1", "topic2"]
        assert chunk.chunk_type == "praise"

    def test_default_values(self):
        chunk = Chunk(
            feedback_id=1,
            text="Test",
            sentiment=0.0,
            topics=[],
            chunk_type="general",
        )

        assert chunk.sentiment == 0.0
        assert chunk.topics == []
        assert chunk.chunk_type == "general"

    def test_sentiment_values(self):
        for sentiment in [1.0, 0.0, -1.0]:
            chunk = Chunk(
                feedback_id=1,
                text="Test",
                sentiment=sentiment,
            )
            assert chunk.sentiment == sentiment

    def test_chunk_type_values(self):
        for chunk_type in ["problem", "praise", "proposal", "solution", "philosophy", "general"]:
            chunk = Chunk(
                feedback_id=1,
                text="Test",
                chunk_type=chunk_type,
            )
            assert chunk.chunk_type == chunk_type
