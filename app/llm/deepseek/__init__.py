"""DeepSeek LLM provider package.

Provides:
    DeepSeekProvider: Фасад для работы с DeepSeek/Qwen через OpenRouter.
    get_llm_provider: Фабричная функция для получения экземпляра провайдера.
"""

from app.llm.deepseek.provider import DeepSeekProvider, get_llm_provider
from app.llm.deepseek.response_parser import (
    build_feedback_result,
    parse_feedbacks_results,
    parse_json_from_response,
)
from app.llm.deepseek.stats_persister import save_chunking_stats_simple, save_stats_to_db

__all__ = [
    "DeepSeekProvider",
    "build_feedback_result",
    "get_llm_provider",
    "parse_feedbacks_results",
    "parse_json_from_response",
    "save_chunking_stats_simple",
    "save_stats_to_db",
]
