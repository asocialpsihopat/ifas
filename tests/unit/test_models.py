from app.db.models import Chunk, ChunkRelation, Feedback, FeedbackAnswer, SourceFeedback


class TestSourceFeedbackModel:
    def test_create_source_feedback(self):
        feedback = SourceFeedback(
            year=2025,
            answers={"question1": "answer1"},
        )

        assert feedback.year == 2025
        assert feedback.answers == {"question1": "answer1"}

    def test_default_values(self):
        feedback = SourceFeedback(year=2025, answers={})

        assert feedback.answers == {}


class TestFeedbackModel:
    def test_create_feedback(self):
        feedback = Feedback(
            source_id=1,
            year=2025,
            age="18—24",
            occupation="IT",
            position="Руководитель",
            first_time=True,
            willing_to_help=False,
            headline="Great festival",
            overall_sentiment=0.7,
            is_detailed=True,
            main_topics=["атмосфера"],
            writing_style="восторженный",
            detailed_topics_overall=["атмосфера", "музыка"],
            response_length=100,
            is_processed=True,
        )

        assert feedback.year == 2025
        assert feedback.age == "18—24"
        assert feedback.occupation == "IT"
        assert feedback.position == "Руководитель"
        assert feedback.first_time is True
        assert feedback.willing_to_help is False
        assert feedback.headline == "Great festival"
        assert feedback.overall_sentiment == 0.7
        assert feedback.is_detailed is True
        assert feedback.main_topics == ["атмосфера"]
        assert feedback.writing_style == "восторженный"
        assert feedback.response_length == 100
        assert feedback.is_processed is True

    def test_default_values(self):
        feedback = Feedback(source_id=1, year=2025, response_length=0)

        assert feedback.age is None
        assert feedback.occupation is None
        assert feedback.position is None
        assert feedback.first_time is None
        assert feedback.willing_to_help is None
        assert feedback.response_length == 0


class TestFeedbackAnswerModel:
    def test_create_feedback_answer(self):
        answer = FeedbackAnswer(
            feedback_id=1,
            question_type="vibe",
            answer_text="Amazing atmosphere text",
            headline="Amazing atmosphere",
            sentiment=0.8,
            is_detailed=True,
            detailed_topics=["атмосфера"],
        )

        assert answer.feedback_id == 1
        assert answer.question_type == "vibe"
        assert answer.answer_text == "Amazing atmosphere text"
        assert answer.headline == "Amazing atmosphere"
        assert answer.sentiment == 0.8
        assert answer.is_detailed is True
        assert answer.detailed_topics == ["атмосфера"]

    def test_default_values(self):
        answer = FeedbackAnswer(
            feedback_id=1,
            question_type="praise",
        )

        assert answer.answer_text is None
        assert answer.headline is None
        assert answer.sentiment is None
        assert answer.is_detailed is None
        assert answer.detailed_topics is None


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
        for chunk_type in ["problem", "praise", "proposal", "solution", "vibe", "general"]:
            chunk = Chunk(
                feedback_id=1,
                text="Test",
                chunk_type=chunk_type,
            )
            assert chunk.chunk_type == chunk_type


class TestChunkRelationModel:
    def test_create_chunk_relation(self):
        relation = ChunkRelation(
            source_chunk_id=1,
            target_chunk_id=2,
            confidence=0.8,
        )

        assert relation.source_chunk_id == 1
        assert relation.target_chunk_id == 2
        assert relation.confidence == 0.8

    def test_default_values(self):
        relation = ChunkRelation(
            source_chunk_id=1,
            target_chunk_id=2,
        )

        assert relation.confidence is None
