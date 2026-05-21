from app.db.models import FeedbackAnswer


class TestFeedbackAnswerModel:
    """Test FeedbackAnswer model with meaningful business logic tests."""

    def test_create_feedback_answer_with_all_fields(self):
        """Test creation with all fields populated."""
        answer = FeedbackAnswer(
            feedback_id=1,
            question_type="personal",
            answer_text="Amazing atmosphere text",
            headline="Amazing atmosphere",
            sentiment=0.8,
            is_detailed=True,
            detailed_topics=["атмосфера"],
        )

        assert answer.feedback_id == 1
        assert answer.question_type == "personal"
        assert answer.answer_text == "Amazing atmosphere text"
        assert answer.headline == "Amazing atmosphere"
        assert answer.sentiment == 0.8
        assert answer.is_detailed is True
        assert answer.detailed_topics == ["атмосфера"]

    def test_default_values(self):
        """Test default values are correctly set."""
        answer = FeedbackAnswer(
            feedback_id=1,
            question_type="praise",
        )
        assert answer.answer_text is None
        assert answer.headline is None
        assert answer.sentiment is None
        assert answer.is_detailed is None
        assert answer.detailed_topics is None
