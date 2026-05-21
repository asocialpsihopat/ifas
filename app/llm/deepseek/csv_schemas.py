"""
Pydantic v2 модели для валидации CSV данных.

Используются для валидации данных из Google Forms CSV
перед сохранением в БД.
"""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator


def create_csv_feedback_row_model():
    """
    Создаёт модель CSVFeedbackRow с описаниями из настроек.

    Returns:
        type: Класс модели с актуальными описаниями вопросов.
    """
    from app.core.config import get_app_settings

    settings = get_app_settings()
    questions = settings.csv.get("questions", {})

    class CSVFeedbackRow(BaseModel):
        """
        Модель для валидации строки CSV из Google Forms.

        Поля соответствуют колонкам CSV файла с ответами респондентов.

        Attributes:
            age: Возрастная группа ("18—24", "25—34", etc.).
            occupation: Сфера работы ("IT", "Маркетинг", etc.).
            position: Должность ("Руководитель", "Сотрудник", etc.).
            first_time: Был ли респондент первый раз на фестивале.
            willing_to_help: Готов ли помочь.
            personal: Ответ на вопрос о личном отношении к фестивалю.
            praise: Ответ на вопрос о похвале.
            problem: Ответ на вопрос о проблемах.
            proposal: Ответ с предложениями.
            solution: Ответ с решениями.
            year: Год фестиваля.
            answered_at: Дата и время ответа.
        """

        age: str | None = Field(default=None, description="Возрастная группа")
        occupation: str | None = Field(default=None, description="Сфера работы")
        position: str | None = Field(default=None, description="Должность")
        first_time: bool | None = Field(default=None, description="Первый раз на фестивале")
        willing_to_help: bool | None = Field(default=None, description="Готов помочь")

        personal: str = Field(default="", description=questions.get("personal", "personal"))
        praise: str = Field(default="", description=questions.get("praise", "praise"))
        problem: str = Field(default="", description=questions.get("problem", "problem"))
        proposal: str = Field(default="", description=questions.get("proposal", "proposal"))
        solution: str = Field(default="", description=questions.get("solution", "solution"))

        year: int | None = Field(default=None, description="Год фестиваля")
        answered_at: datetime | None = Field(default=None, description="Дата и время ответа")

        @field_validator("first_time", mode="before")
        @classmethod
        def validate_first_time(cls, v):
            """Валидирует поле 'первый раз'."""
            if v is None or v == "":
                return None
            if isinstance(v, bool):
                return v
            return str(v).strip().lower().startswith("да")

        @field_validator("willing_to_help", mode="before")
        @classmethod
        def validate_willing_to_help(cls, v):
            """Валидирует поле 'готов помочь'."""
            if v is None or v == "":
                return None
            if isinstance(v, bool):
                return v
            return str(v).strip().lower().startswith("да")

        @field_validator("age", mode="before")
        @classmethod
        def validate_age(cls, v: str | None) -> str | None:
            """Валидирует формат возрастной группы."""
            if v is None or v == "":
                return None
            valid_ages = ["18—24", "25—34", "35—44", "45—54", "55—64", "65+"]
            if v not in valid_ages:
                return v
            return v

    return CSVFeedbackRow
