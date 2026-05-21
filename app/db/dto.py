from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class AnswerTexts:
    """
    Тексты ответов отзыва.

    Attributes:
        personal: Текст ответа на вопрос о личном отношении к фестивалю.
        praise: Текст ответа на вопрос о похвале.
        problem: Текст ответа на вопрос о проблеме.
        solution: Текст ответа на вопрос о решении.
        proposal: Текст ответа на вопрос о предложении.
    """

    personal: str = ""
    praise: str = ""
    problem: str = ""
    solution: str = ""
    proposal: str = ""

    @staticmethod
    def from_dict(data: dict) -> "AnswerTexts":
        """Создаёт AnswerTexts из dict."""
        return AnswerTexts(
            personal=data.get("personal", data.get("vibe", "")),
            praise=data.get("praise", ""),
            problem=data.get("problem", ""),
            solution=data.get("solution", ""),
            proposal=data.get("proposal", ""),
        )


@dataclass(frozen=True)
class FeedbackInput:
    """
    Входные данные отзыва для LLM-обработки.

    Используется вместо dict для типизированной передачи
    данных отзыва между слоями (tasks → services → LLM).

    Attributes:
        feedback_id: ID отзыва.
        year: Год фестиваля.
        answers: Тексты ответов на вопросы.
        source_feedback_id: ID записи в source_feedbacks (опционально).
        age: Возрастная группа (опционально).
        occupation: Сфера деятельности (опционально).
        answers_basics: Базовые метаданные ответов со stage1 (опционально).
    """

    feedback_id: int
    year: int
    answers: AnswerTexts
    source_feedback_id: int | None = None
    age: str | None = None
    occupation: str | None = None
    answers_basics: dict | None = None

    @staticmethod
    def from_dict(data: dict) -> "FeedbackInput":
        """Создаёт FeedbackInput из dict."""
        return FeedbackInput(
            feedback_id=data.get("feedback_id", data.get("id")),
            year=data.get("year", 0),
            answers=AnswerTexts.from_dict(data.get("answers", {})),
            source_feedback_id=data.get("source_feedback_id"),
            age=data.get("age"),
            occupation=data.get("occupation"),
            answers_basics=data.get("answers_basics"),
        )

    def to_dict(self) -> dict:
        """Сериализует FeedbackInput в dict (для Celery/JSON)."""
        result = {
            "feedback_id": self.feedback_id,
            "year": self.year,
            "answers": {
                "personal": self.answers.personal,
                "praise": self.answers.praise,
                "problem": self.answers.problem,
                "solution": self.answers.solution,
                "proposal": self.answers.proposal,
            },
        }
        if self.source_feedback_id is not None:
            result["source_feedback_id"] = self.source_feedback_id
        if self.age is not None:
            result["age"] = self.age
        if self.occupation is not None:
            result["occupation"] = self.occupation
        if self.answers_basics is not None:
            result["answers_basics"] = self.answers_basics
        return result

    @property
    def feedback_ids(self) -> list[int]:
        """Возвращает список ID для batch_batcher совместимости."""
        return [self.feedback_id]


@dataclass
class BatchStatsDTO:
    """
    DTO для представления статистики обработки батча отзывов.

    Содержит агрегированную информацию о батче: количество отзывов,
    токены, время обработки, стоимость и количество созданных чанков.

    Attributes:
        id: ID записи статистики в базе данных.
        batch_count: Количество отзывов в батче.
        total_chunks: Общее количество чанков, созданных из этого батча.
        total_tokens: Общее количество токенов в запросе.
        prompt_tokens: Количество токенов в запросе (prompt).
        reasoning_tokens: Количество токенов в reasoning (если есть).
        completion_tokens: Количество токенов в ответе.
        duration_ms: Время выполнения запроса в миллисекундах.
        cost: Стоимость запроса в USD.
        created_at: Дата и время создания записи.
        stage: Этап обработки (stage1, stage2, или None для старых записей).
    """

    id: int
    batch_count: int | None
    total_chunks: int
    total_tokens: int | None
    prompt_tokens: int | None
    reasoning_tokens: int | None
    completion_tokens: int | None
    duration_ms: float | None
    cost: float | None
    created_at: datetime
    stage: str | None
    feedback_ids: list[int] | None
    reasoning_text: str | None


@dataclass
class BatchSummaryDTO:
    """
    DTO для агрегированной статистики по всем батчам.

    Используется для отображения сводных показателей
    (сумма, среднее, медиана) по всем батчам.

    Attributes:
        batches_count: Количество батчей.
        total_feedbacks: Общее количество обработанных отзывов.
        total_chunks: Общее количество созданных чанков.
        tokens_stats: Статистика по токенам (sum, avg, median, min, max).
        cost_stats: Статистика по стоимости.
        duration_stats: Статистика по времени выполнения.
        chunks_per_feedback_stats: Статистика по чанкам на отзыв (min, max, avg, median).
        chunks_per_batch_stats: Статистика по чанкам на батч (min, max, avg, median).
        chars_per_feedback_stats: Статистика по символам на отзыв (sum, avg, median, min, max).
        chars_per_batch_stats: Статистика по символам на батч (sum, avg, median, min, max).
    """

    batches_count: int
    total_feedbacks: int
    total_chunks: int
    tokens_stats: dict
    prompt_tokens_stats: dict
    reasoning_tokens_stats: dict
    completion_tokens_stats: dict
    cost_stats: dict
    duration_stats: dict
    chunks_per_feedback_stats: dict
    chunks_per_batch_stats: dict
    chars_per_feedback_stats: dict
    chars_per_batch_stats: dict


@dataclass(frozen=True)
class LLMMetrics:
    """
    Метрики LLM взаимодействия.

    Упаковывает все метрики, связанные с LLM вызовом, в один объект
    для удобства передачи между слоями приложения.

    Attributes:
        prompt_tokens: Токены в запросе.
        completion_tokens: Токены в ответе.
        reasoning_tokens: Токены в reasoning (если есть).
        total_tokens: Всего токенов.
        cost: Стоимость в USD.
        duration_ms: Время выполнения в миллисекундах.
        llm_request_id: ID запроса к LLM.
        model: Название модели LLM.
        provider: Провайдер LLM.
        reasoning_text: Текст reasoning от LLM.
    """

    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    reasoning_tokens: int | None = None
    total_tokens: int | None = None
    cost: float | None = None
    duration_ms: float | None = None
    llm_request_id: str | None = None
    model: str | None = None
    provider: str | None = None
    reasoning_text: str | None = None


@dataclass
class FeedbackBatchDTO:
    """
    DTO для представления батча отзывов.

    Содержит полную информацию о батче: состав, статус,
    метрики LLM и временные метки.

    Attributes:
        id: ID батча.
        feedback_ids: Список ID отзывов в батче.
        batch_count: Количество отзывов в батче.
        total_chunks: Общее количество чанков в батче.
        stage: Этап обработки (stage1, stage2).
        status: Статус (NEW, PROCESSING, COMPLETED, FAILED).
        llm_request_id: ID запроса к LLM.
        model: Название модели LLM.
        provider: Провайдер LLM.
        prompt_tokens: Токены в запросе.
        completion_tokens: Токены в ответе.
        reasoning_tokens: Токены в reasoning.
        total_tokens: Всего токенов.
        cost: Стоимость в USD.
        duration_ms: Время выполнения в миллисекундах.
        reasoning_text: Текст reasoning.
        created_at: Дата создания.
        completed_at: Дата завершения.
    """

    id: int
    feedback_ids: list[int] | None
    batch_count: int | None
    total_chunks: int
    stage: str | None
    status: str | None
    llm_request_id: str | None
    model: str | None
    provider: str | None
    prompt_tokens: int | None
    completion_tokens: int | None
    reasoning_tokens: int | None
    total_tokens: int | None
    cost: float | None
    duration_ms: float | None
    reasoning_text: str | None
    created_at: datetime
    completed_at: datetime | None
