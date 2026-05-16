"""
Фабрики для создания тестовых данных.

Позволяют создавать объекты моделей с минимальным boilerplate.

Example:
    feedback = FeedbackFactory()
    chunk = ChunkFactory(feedback_id=feedback.id)
"""

from datetime import UTC, datetime

from app.db.models import (
    Chunk,
    ChunkTopic,
    Feedback,
    FeedbackAnswer,
    FeedbackBatch,
    Question,
    SourceFeedback,
    Topic,
)


class SourceFeedbackFactory:
    """Фабрика для создания SourceFeedback."""

    @staticmethod
    def build(**kwargs) -> SourceFeedback:
        defaults = {
            "year": 2025,
            "answers": {"praise": "Всё было отлично!", "problem": "Нет парковки"},
        }
        defaults.update(kwargs)
        return SourceFeedback(**defaults)


class FeedbackFactory:
    """Фабрика для создания Feedback."""

    @staticmethod
    def build(source_id: int = 1, **kwargs) -> Feedback:
        defaults = {
            "source_id": source_id,
            "year": 2025,
            "age": "25-34",
            "occupation": "IT",
            "position": "Developer",
            "is_processed": False,
            "response_length": 100,
        }
        defaults.update(kwargs)
        return Feedback(**defaults)


class FeedbackAnswerFactory:
    """Фабрика для создания FeedbackAnswer."""

    @staticmethod
    def build(feedback_id: int = 1, question_type: str = "praise", **kwargs) -> FeedbackAnswer:
        defaults = {
            "feedback_id": feedback_id,
            "question_type": question_type,
            "answer_text": "Всё понравилось!",
        }
        defaults.update(kwargs)
        return FeedbackAnswer(**defaults)


class ChunkFactory:
    """Фабрика для создания Chunk."""

    @staticmethod
    def build(feedback_id: int = 1, **kwargs) -> Chunk:
        defaults = {
            "feedback_id": feedback_id,
            "text": "Отличная организация и атмосфера",
            "chunk_type": "praise",
            "sentiment": 0.8,
            "position": 0,
        }
        defaults.update(kwargs)
        return Chunk(**defaults)


class TopicFactory:
    """Фабрика для создания Topic."""

    @staticmethod
    def build(normalized_name: str = "организация", **kwargs) -> Topic:
        defaults = {
            "normalized_name": normalized_name,
            "display_name": normalized_name,
        }
        defaults.update(kwargs)
        return Topic(**defaults)


class ChunkTopicFactory:
    """Фабрика для создания ChunkTopic."""

    @staticmethod
    def build(chunk_id: int = 1, topic_id: int = 1, **kwargs) -> ChunkTopic:
        defaults = {
            "chunk_id": chunk_id,
            "topic_id": topic_id,
        }
        defaults.update(kwargs)
        return ChunkTopic(**defaults)


class FeedbackBatchFactory:
    """Фабрика для создания FeedbackBatch."""

    @staticmethod
    def build(**kwargs) -> FeedbackBatch:
        defaults = {
            "feedback_ids": [1, 2, 3],
            "stage": "stage1",
            "status": "PENDING",
        }
        defaults.update(kwargs)
        return FeedbackBatch(**defaults)


class QuestionFactory:
    """Фабрика для создания Question."""

    @staticmethod
    def build(**kwargs) -> Question:
        defaults = {
            "text": "Что понравилось на фестивале?",
            "answer": "Организация и атмосфера",
            "feedback_ids": [1, 2],
            "created_at": datetime.now(UTC),
        }
        defaults.update(kwargs)
        return Question(**defaults)
