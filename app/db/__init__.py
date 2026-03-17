"""
База данных - модели и утилиты.

Этот модуль должен быть импортирован для регистрации всех моделей в Base.metadata
перед вызовом create_all().
"""

from app.db.models import (
    Chunk,  # noqa: F401
    Feedback,  # noqa: F401
    ProblemSolutionMapping,  # noqa: F401
    Question,  # noqa: F401
    RawFeedback,  # noqa: F401
)
