from dataclasses import dataclass
from datetime import datetime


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
    feedback_ids: list[int] | None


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
