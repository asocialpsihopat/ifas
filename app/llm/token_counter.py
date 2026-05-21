"""
Модуль для подсчёта токенов в текстах.

Используется для динамического формирования батчей на основе
реального количества токенов. Поддерживает tiktoken (точная оценка)
и char-based метод (для отладки).

Functions:
    count_tokens: Подсчёт токенов в тексте.
    count_feedback_tokens: Подсчёт токенов всех ответов отзыва.
    estimate_batch_overhead: Подсчёт фиксированных токенов промпта.
    estimate_available_tokens: Расчёт доступных токенов для ответов в батче.
"""

import json
from functools import lru_cache

import tiktoken

from app.llm.base import TOOL_STAGE1_CHUNKING, TOOL_STAGE2_ANALYSIS

_tokenizer: tiktoken.Encoding | None = None


def _get_tokenizer() -> tiktoken.Encoding:
    """
    Возвращает кэшированный токенизатор tiktoken (cl100k_base).

    Returns:
        tiktoken.Encoding: Токенизатор для OpenAI/DeepSeek моделей.
    """
    global _tokenizer
    if _tokenizer is None:
        _tokenizer = tiktoken.get_encoding("cl100k_base")
    return _tokenizer


def count_tokens(text: str) -> int:
    """
    Подсчитывает количество токенов в тексте.

    Использует tiktoken с кодировкой cl100k_base, которая подходит
    для моделей OpenAI и DeepSeek. В режиме отладки использует
    char-based оценку (1 токен ≈ 4 символа).

    Args:
        text: Текст для подсчёта токенов.

    Returns:
        int: Количество токенов в тексте.
    """
    from app.core.config import get_app_settings

    app_settings = get_app_settings()
    method = app_settings.token_estimation_method

    if method == "chars":
        return len(text) // 4

    tokenizer = _get_tokenizer()
    return len(tokenizer.encode(text))


def count_feedback_tokens(answers: dict[str, str]) -> int:
    """
    Подсчитывает общее количество токенов всех ответов отзыва.

    Суммирует токены всех непустых ответов (personal, praise, problem,
    solution, proposal). Тексты вопросов не учитываются.

    Args:
        answers: Словарь ответов {question_type: answer_text}.

    Returns:
        int: Суммарное количество токенов всех ответов.
    """
    total = 0
    for answer_text in answers.values():
        if answer_text:
            total += count_tokens(answer_text)
    return total


@lru_cache(maxsize=2)
def estimate_batch_overhead(stage: str = "stage1") -> int:
    """
    Оценивает количество токенов в фиксированной части промпта.

    Включает:
    - System prompt (preamble + инструкции)
    - User template (заголовок + форматирование)
    - Tool schema (JSON schema для function calling)

    Эти токены добавляются один раз на батч, независимо от количества
    отзывов в батче.

    Args:
        stage: Этап обработки ("stage1" или "stage2").

    Returns:
        int: Приблизительное количество токенов в фиксированной части.
    """
    from app.core.config import get_app_settings

    app_settings = get_app_settings()

    system_tokens = 0
    user_template_tokens = 0
    tool_schema_tokens = 0

    prompts = app_settings._data.get("prompts", {})

    if stage == "stage1":
        stage_config = prompts.get("chunking_stage1", {})
    else:
        stage_config = prompts.get("chunking_stage2", {})

    system_prompt = stage_config.get("system", "")
    if system_prompt:
        system_tokens = count_tokens(system_prompt)

    user_template = stage_config.get("user_template", "")
    if user_template:
        user_template_tokens = count_tokens(user_template)

    tool_schema = TOOL_STAGE1_CHUNKING if stage == "stage1" else TOOL_STAGE2_ANALYSIS
    tool_schema_str = json.dumps(tool_schema, ensure_ascii=False)
    tool_schema_tokens = count_tokens(tool_schema_str)

    total = system_tokens + user_template_tokens + tool_schema_tokens

    return max(total, 500)


def estimate_available_tokens(
    stage: str = "stage1",
    max_batch_tokens: int | None = None,
    reserve_tokens: int | None = None,
) -> int:
    """
    Рассчитывает количество токенов доступных для ответов в батче.

    ВАЖНО: reserve_tokens - это ограничение на output (max_completion_tokens),
    а не резерв, который нужно вычесть из input.

    Формула для проверки при группировке:
    - input + output ≤ max_completion_tokens (384K для deepseek-v4-flash)
    - output ≈ 2 × input (для stage1: чанки дублируют input)
    - Значит: input + 2*input = 3*input ≤ reserve_tokens
    - input ≤ reserve_tokens / 3

    FFD алгоритм использует эту функцию для определения
    сколько токенов feedback может поместиться в батч.

    Args:
        stage: Этап обработки.
        max_batch_tokens: Максимальный размер батча (без указания берётся из конфига).
        reserve_tokens: Ограничение на output LLM (max_completion_tokens).

    Returns:
        int: Количество токенов доступных для текстов ответов (input).
    """
    from app.core.config import get_app_settings

    app_settings = get_app_settings()

    if max_batch_tokens is None:
        max_batch_tokens = app_settings.max_batch_tokens
    if reserve_tokens is None:
        # Для stage2 используем stage2_reserve_tokens если доступно
        if stage == "stage2":
            reserve_tokens = getattr(
                app_settings, "stage2_reserve_tokens", app_settings.reserve_tokens_for_response
            )
        else:
            reserve_tokens = app_settings.reserve_tokens_for_response

    overhead = estimate_batch_overhead(stage)

    # Доступно для input = max_batch_tokens (контекстное окно минус overhead)
    available = max_batch_tokens - overhead

    # Дополнительная проверка: input * 3 ≤ reserve_tokens (для stage1)
    # Это гарантирует что output поместится в reserve_tokens
    if stage == "stage1":
        max_input_by_output = reserve_tokens // 3
        available = min(available, max_input_by_output)
    elif stage == "stage2":
        # Stage2: output меньше (обобщение), больше reasoning
        max_input_by_output = reserve_tokens // 2
        available = min(available, max_input_by_output)

    return max(available, 1000)
