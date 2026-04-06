"""
Модуль для построения LLM промптов без выполнения.

Разделяет логику построения промптов от выполнения LLM запросов.
Позволяет:
- Динамический батчинг для автоматической обработки
- Ручные LLM workflows (сгенерировать промпты, обработать внешне, импортировать результаты)

Classes:
    LlmPrompt: Датакласс для представления готового промпта.
    PromptBuilder: Строит промпты без выполнения LLM запросов.
"""

import json
from dataclasses import dataclass, field
from typing import Any

from app.db.dto import FeedbackInput
from app.llm.base import TOOL_STAGE1_CHUNKING, TOOL_STAGE2_ANALYSIS


@dataclass
class LlmPrompt:
    """
    Представляет готовый промпт для LLM.

    Attributes:
        messages: Список сообщений [{"role": "system/user", "content": "..."}].
        tool_schema: JSON схема для function calling.
        metadata: Метаданные промпта (feedback_ids, stage и т.д.).
    """

    messages: list[dict[str, str]]
    tool_schema: dict[str, Any] | None
    metadata: dict[str, Any] = field(default_factory=dict)


class PromptBuilder:
    """
    Строит промпты для LLM без выполнения запросов.

    Позволяет отделить логику построения промптов от их выполнения,
    что даёт гибкость в использовании:
    - Для автоматической обработки с динамическим батчингом
    - Для ручных workflows с внешней обработкой
    """

    def build_batch_prompt(
        self,
        feedbacks: list[dict] | list[FeedbackInput],
        stage: str,
        system_prompt: str,
        user_template: str,
    ) -> LlmPrompt:
        """
        Строит промпт для batch обработки отзывов.

        Args:
            feedbacks: Список отзывов (dict или FeedbackInput).
            stage: Этап обработки ("stage1" или "stage2").
            system_prompt: Системный промпт.
            user_template: Шаблон пользовательского промпта.

        Returns:
            LlmPrompt: Готовый промпт для выполнения.
        """
        user_content = self._build_user_content(feedbacks, user_template)
        messages = [{"role": "user", "content": user_content}]

        if system_prompt:
            messages.insert(0, {"role": "system", "content": system_prompt})

        tool_schema = TOOL_STAGE2_ANALYSIS if stage == "stage2" else TOOL_STAGE1_CHUNKING

        feedback_ids = []
        for fb in feedbacks:
            if isinstance(fb, FeedbackInput):
                feedback_ids.append(fb.feedback_id)
            else:
                fid = fb.get("feedback_id") or fb.get("id")
                feedback_ids.append(fid)

        return LlmPrompt(
            messages=messages,
            tool_schema=tool_schema,
            metadata={
                "feedback_ids": feedback_ids,
                "stage": stage,
                "feedback_count": len(feedbacks),
            },
        )

    def _build_user_content(
        self,
        feedbacks: list[dict] | list[FeedbackInput],
        template: str,
    ) -> str:
        """
        Форматирует feedbacks в пользовательский контент.

        Args:
            feedbacks: Список отзывов (dict или FeedbackInput).
            template: Шаблон с плейсхолдером {feedbacks}.

        Returns:
            Отформатированная строка с данными отзывов.
        """
        feedbacks_json = []
        for fb in feedbacks:
            if isinstance(fb, FeedbackInput):
                fb_data = {
                    "id": fb.feedback_id,
                    "year": fb.year,
                    "answers": {
                        "vibe": fb.answers.vibe,
                        "praise": fb.answers.praise,
                        "problem": fb.answers.problem,
                        "solution": fb.answers.solution,
                        "proposal": fb.answers.proposal,
                    },
                }
                if fb.answers_basics is not None:
                    fb_data["answers_basics"] = fb.answers_basics
            else:
                fb_data = {
                    "id": fb.get("feedback_id", fb.get("id")),
                    "year": fb.get("year"),
                    "answers": {
                        "vibe": fb.get("answers", {}).get("vibe", ""),
                        "praise": fb.get("answers", {}).get("praise", ""),
                        "problem": fb.get("answers", {}).get("problem", ""),
                        "solution": fb.get("answers", {}).get("solution", ""),
                        "proposal": fb.get("answers", {}).get("proposal", ""),
                    },
                }
                if "answers_basics" in fb:
                    fb_data["answers_basics"] = fb["answers_basics"]
            feedbacks_json.append(fb_data)

        feedbacks_block = json.dumps(feedbacks_json, ensure_ascii=False, indent=2)
        return template.format(feedbacks=feedbacks_block)
