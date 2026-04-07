"""
Pydantic v2 модели для валидации CSV данных.

Используются для валидации данных из Google Forms CSV
перед сохранением в БД.

Classes:
    CSVFeedbackRow: Валидация строки CSV.
"""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator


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
        vibe: Ответ на вопрос о вайбе.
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

    vibe: str = Field(default="", description="Что такое «Бессонница» для вас?")
    praise: str = Field(default="", description="Что было сделано особенно круто?")
    problem: str = Field(default="", description="Что не понравилось?")
    proposal: str = Field(default="", description="Новые идеи")
    solution: str = Field(default="", description="Как решить проблемы")

    year: int | None = Field(default=None, description="Год фестиваля")
    answered_at: datetime | None = Field(default=None, description="Дата и время ответа")

    @field_validator("age")
    @classmethod
    def validate_age(cls, v: str | None) -> str | None:
        """Валидирует формат возрастной группы."""
        if v is None or v == "":
            return None
        valid_ages = ["18—24", "25—34", "35—44", "45—54", "55—64", "65+"]
        if v not in valid_ages:
            return v
        return v

    @field_validator("first_time", mode="before")
    @classmethod
    def validate_first_time(cls, v) -> bool | None:
        """Валидирует поле 'первый раз'."""
        if v is None or v == "":
            return None
        if isinstance(v, bool):
            return v
        return str(v).strip().lower().startswith("да")

    @field_validator("willing_to_help", mode="before")
    @classmethod
    def validate_willing_to_help(cls, v) -> bool | None:
        """Валидирует поле 'готов помочь'."""
        if v is None or v == "":
            return None
        if isinstance(v, bool):
            return v
        return str(v).strip().lower().startswith("да")
