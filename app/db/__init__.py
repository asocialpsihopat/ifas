"""
База данных - модели и утилиты.

Этот модуль должен быть импортирован для регистрации всех моделей в Base.metadata
перед вызовом create_all().
"""

from app.db.models import Chunk  # noqa: F401
from app.db.models import Feedback  # noqa: F401
from app.db.models import ProblemSolutionMapping  # noqa: F401
from app.db.models import Question  # noqa: F401
from app.db.models import RawFeedback  # noqa: F401
