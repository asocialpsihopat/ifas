"""DeepSeek LLM provider package.

Provides:
    DeepSeekProvider: Фасад для работы с DeepSeek/Qwen через OpenRouter.
    get_llm_provider: Фабричная функция для получения экземпляра провайдера.
    create_csv_feedback_row_model: Фабричная функция для создания модели CSV.
"""


# Ленивый импорт для избежания циклических импортов
def __getattr__(name):
    if name == "DeepSeekProvider":
        from app.llm.deepseek.provider import DeepSeekProvider

        return DeepSeekProvider
    elif name == "get_llm_provider":
        from app.llm.deepseek.provider import get_llm_provider

        return get_llm_provider
    elif name == "create_csv_feedback_row_model":
        from app.llm.deepseek.csv_schemas import create_csv_feedback_row_model

        return create_csv_feedback_row_model
    elif name in [
        "parse_feedback_results",
        "parse_feedback_results_v2",
        "parse_json_from_response",
    ]:
        from app.llm.deepseek.response_parser import (
            parse_feedback_results,
            parse_feedback_results_v2,
            parse_json_from_response,
        )

        if name == "parse_feedback_results":
            return parse_feedback_results
        elif name == "parse_feedback_results_v2":
            return parse_feedback_results_v2
        elif name == "parse_json_from_response":
            return parse_json_from_response
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "DeepSeekProvider",
    "create_csv_feedback_row_model",
    "get_llm_provider",
    "parse_feedback_results",
    "parse_feedback_results_v2",
    "parse_json_from_response",
]
