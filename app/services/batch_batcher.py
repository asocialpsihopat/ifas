"""
Модуль группировки отзывов в батчи на основе токенов.

Реализует FFD (First-Fit Decreasing) алгоритм для формирования
оптимальных батчей при массовой загрузке CSV.

Algorithms:
    group_by_tokens_ffd: FFD-группировка отзывов в батчи.
    group_by_tokens_greedy: Простой жадный алгоритм (меньше итераций).

Functions:
    create_token_batches: Создание батчей из списка feedback_ids с токенами.
"""

from app.llm.token_counter import estimate_available_tokens


def group_by_tokens_ffd(
    feedbacks: list[tuple[int, int]],
    available_tokens: int,
) -> list[list[int]]:
    """
    Группирует отзывы в батчи используя FFD (First-Fit Decreasing) алгоритм.

    Алгоритм:
    1. Сортируем отзывы по убыванию количества токенов
    2. Жадно размещаем каждый отзыв в первый подходящий батч
    3. Если отзыв не помещается ни в один существующий батч - создаём новый
    4. "Кит" (отзыв > available_tokens) отправляется отдельным батчем

    FFD даёт лучшее заполнение батчей чем простой greedy, но требует
    предварительной сортировки.

    Args:
        feedbacks: Список кортежей (feedback_id, tokens).
        available_tokens: Максимальное количество токенов для текстов ответов
            (без учёта overhead и reserve).

    Returns:
        list[list[int]]: Список батчей, где каждый батч - список feedback_ids.
    """
    if not feedbacks:
        return []

    sorted_feedbacks = sorted(feedbacks, key=lambda x: x[1], reverse=True)

    batches: list[list[tuple[int, int]]] = []
    batch_tokens: list[int] = []

    for feedback_id, tokens in sorted_feedbacks:
        if tokens > available_tokens:
            batches.append([(feedback_id, tokens)])
            batch_tokens.append(tokens)
            continue

        placed = False
        for i, current_tokens in enumerate(batch_tokens):
            if current_tokens + tokens <= available_tokens:
                batches[i].append((feedback_id, tokens))
                batch_tokens[i] = current_tokens + tokens
                placed = True
                break

        if not placed:
            batches.append([(feedback_id, tokens)])
            batch_tokens.append(tokens)

    return [[fb_id for fb_id, _ in batch] for batch in batches]


def group_by_tokens_greedy(
    feedbacks: list[tuple[int, int]],
    available_tokens: int,
) -> list[list[int]]:
    """
    Группирует отзывы в батчи используя простой жадный алгоритм.

    Алгоритм:
    1. Идём по списку отзывов по порядку
    2. Добавляем отзыв в текущий батч, пока не превысим лимит
    3. Если превысили - создаём новый батч
    4. "Кит" отправляется отдельным батчем

    Проще чем FFD, но может давать менее оптимальное заполнение.

    Args:
        feedbacks: Список кортежей (feedback_id, tokens).
        available_tokens: Максимальное количество токенов для текстов ответов.

    Returns:
        list[list[int]]: Список батчей, где каждый батч - список feedback_ids.
    """
    if not feedbacks:
        return []

    batches: list[list[int]] = []
    current_batch: list[int] = []
    current_tokens = 0

    for feedback_id, tokens in feedbacks:
        if tokens > available_tokens:
            if current_batch:
                batches.append(current_batch)
                current_batch = []
                current_tokens = 0
            batches.append([feedback_id])
            continue

        if current_tokens + tokens <= available_tokens:
            current_batch.append(feedback_id)
            current_tokens += tokens
        else:
            if current_batch:
                batches.append(current_batch)
            current_batch = [feedback_id]
            current_tokens = tokens

    if current_batch:
        batches.append(current_batch)

    return batches


def create_token_batches(
    feedbacks: list[tuple[int, int]],
    stage: str = "stage1",
) -> list[list[int]]:
    """
    Создаёт батчи из списка feedback_ids с оценкой количества токенов.

    Использует FFD-алгоритм для оптимального заполнения батчей.
    Учитывает overhead промпта и reserve для ответа LLM.

    Args:
        feedbacks: Список кортежей (feedback_id, tokens).
        stage: Этап обработки ("stage1" или "stage2").

    Returns:
        list[list[int]]: Список батчей feedback_ids.
    """
    if not feedbacks:
        return []

    available = estimate_available_tokens(stage)

    return group_by_tokens_ffd(feedbacks, available)


def create_token_batches_from_dict(
    feedback_tokens: dict[int, int],
    stage: str = "stage1",
) -> list[list[int]]:
    """
    Создаёт батчи из словаря {feedback_id: tokens}.

    Удобная обёртка над create_token_batches для работы со словарём.

    Args:
        feedback_tokens: Словарь {feedback_id: tokens}.
        stage: Этап обработки.

    Returns:
        list[list[int]]: Список батчей feedback_ids.
    """
    if not feedback_tokens:
        return []

    feedbacks = list(feedback_tokens.items())
    return create_token_batches(feedbacks, stage)
