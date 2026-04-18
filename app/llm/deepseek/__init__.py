"""DeepSeek LLM provider package.

Provides:
    DeepSeekProvider: Фасад для работы с DeepSeek/Qwen через OpenRouter.
    get_llm_provider: Фабричная функция для получения экземпляра провайдера.
"""

from app.llm.deepseek.provider import DeepSeekProvider, get_llm_provider
from app.llm.deepseek.response_parser import (
    parse_feedbacks_results,
    parse_feedbacks_results_v2,
    parse_json_from_response,
)

__all__ = [
    "DeepSeekProvider",
    "get_llm_provider",
    "parse_feedbacks_results",
    "parse_feedbacks_results_v2",
    "parse_json_from_response",
]
