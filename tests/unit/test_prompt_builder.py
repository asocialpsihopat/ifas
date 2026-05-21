"""Tests for PromptBuilder module."""

import json

from app.db.dto import AnswerTexts, FeedbackInput
from app.llm.base import TOOL_STAGE1_CHUNKING, TOOL_STAGE2_ANALYSIS
from app.services.prompt_builder import LlmPrompt, PromptBuilder


class TestLlmPrompt:
    """Tests for LlmPrompt dataclass."""

    def test_create_with_required_fields(self):
        """Тест создания с обязательными полями."""
        messages = [{"role": "user", "content": "test"}]
        prompt = LlmPrompt(messages=messages, tool_schema=None)

        assert prompt.messages == messages
        assert prompt.tool_schema is None
        assert prompt.metadata == {}

    def test_create_with_all_fields(self):
        """Тест создания со всеми полями."""
        messages = [{"role": "system", "content": "system"}]
        tool_schema = {"type": "function"}
        metadata = {"stage": "stage1", "feedback_count": 5}

        prompt = LlmPrompt(
            messages=messages,
            tool_schema=tool_schema,
            metadata=metadata,
        )

        assert prompt.messages == messages
        assert prompt.tool_schema == tool_schema
        assert prompt.metadata == metadata

    def test_metadata_default_empty(self):
        """Тест что metadata по умолчанию пустой словарь."""
        prompt = LlmPrompt(messages=[], tool_schema=None)

        assert prompt.metadata == {}


class TestPromptBuilder:
    """Tests for PromptBuilder class."""

    def setup_method(self):
        """Setup для каждого теста."""
        self.builder = PromptBuilder()

    def test_build_batch_prompt_stage1(self):
        """Тест построения промпта для stage1."""
        feedbacks = [
            FeedbackInput(
                feedback_id=1,
                year=2025,
                answers=AnswerTexts(personal="Great!", praise="Amazing!"),
            )
        ]
        system_prompt = "You are a helpful assistant."
        user_template = "Analyze: {feedbacks}"

        result = self.builder.build_batch_prompt(
            feedbacks=feedbacks,
            stage="stage1",
            system_prompt=system_prompt,
            user_template=user_template,
        )

        assert isinstance(result, LlmPrompt)
        assert len(result.messages) == 2
        assert result.messages[0]["role"] == "system"
        assert result.messages[0]["content"] == system_prompt
        assert result.messages[1]["role"] == "user"
        assert result.tool_schema == TOOL_STAGE1_CHUNKING
        assert result.metadata["stage"] == "stage1"
        assert result.metadata["feedback_count"] == 1
        assert 1 in result.metadata["feedback_ids"]

    def test_build_batch_prompt_stage2(self):
        """Тест построения промпта для stage2."""
        feedbacks = [
            FeedbackInput(
                feedback_id=2,
                year=2025,
                answers=AnswerTexts(personal="Good", problem="Issues"),
            )
        ]
        system_prompt = "You are an analyst."
        user_template = "Analyze feedback: {feedbacks}"

        result = self.builder.build_batch_prompt(
            feedbacks=feedbacks,
            stage="stage2",
            system_prompt=system_prompt,
            user_template=user_template,
        )

        assert result.tool_schema == TOOL_STAGE2_ANALYSIS
        assert result.metadata["stage"] == "stage2"

    def test_build_batch_prompt_multiple_feedbacks(self):
        """Тест построения промпта для нескольких отзывов."""
        feedbacks = [
            FeedbackInput(
                feedback_id=1,
                year=2025,
                answers=AnswerTexts(personal="First"),
            ),
            FeedbackInput(
                feedback_id=2,
                year=2025,
                answers=AnswerTexts(praise="Second"),
            ),
            FeedbackInput(
                feedback_id=3,
                year=2025,
                answers=AnswerTexts(problem="Third"),
            ),
        ]

        result = self.builder.build_batch_prompt(
            feedbacks=feedbacks,
            stage="stage1",
            system_prompt="System",
            user_template="{feedbacks}",
        )

        assert result.metadata["feedback_count"] == 3
        assert result.metadata["feedback_ids"] == [1, 2, 3]

    def test_build_batch_prompt_with_answers_basics(self):
        """Тест что answers_basics включается в вывод."""
        feedbacks = [
            FeedbackInput(
                feedback_id=1,
                year=2025,
                answers=AnswerTexts(personal="Test"),
                answers_basics={"personal": {"sentiment": 0.8, "is_detailed": True}},
            )
        ]

        result = self.builder.build_batch_prompt(
            feedbacks=feedbacks,
            stage="stage2",
            system_prompt="System",
            user_template="{feedbacks}",
        )

        content = result.messages[1]["content"]
        parsed = json.loads(content)
        assert "answers_basics" in parsed[0]
        assert parsed[0]["answers_basics"]["personal"]["sentiment"] == 0.8

    def test_build_batch_prompt_empty_feedbacks(self):
        """Тест с пустым списком отзывов."""
        result = self.builder.build_batch_prompt(
            feedbacks=[],
            stage="stage1",
            system_prompt="System",
            user_template="{feedbacks}",
        )

        assert result.metadata["feedback_count"] == 0
        assert result.metadata["feedback_ids"] == []
        content = result.messages[1]["content"]
        assert "[]" in content

    def test_build_batch_prompt_preserves_answer_types(self):
        """Тест что все типы ответов сохраняются."""
        feedbacks = [
            FeedbackInput(
                feedback_id=1,
                year=2025,
                answers=AnswerTexts(
                    personal="Vibe answer",
                    praise="Praise answer",
                    problem="Problem answer",
                    solution="Solution answer",
                    proposal="Proposal answer",
                ),
            )
        ]

        result = self.builder.build_batch_prompt(
            feedbacks=feedbacks,
            stage="stage1",
            system_prompt="System",
            user_template="{feedbacks}",
        )

        content = result.messages[1]["content"]
        parsed = json.loads(content)

        assert parsed[0]["answers"]["personal"] == "Vibe answer"
        assert parsed[0]["answers"]["praise"] == "Praise answer"
        assert parsed[0]["answers"]["problem"] == "Problem answer"
        assert parsed[0]["answers"]["solution"] == "Solution answer"
        assert parsed[0]["answers"]["proposal"] == "Proposal answer"

    def test_build_batch_prompt_missing_answer_types_default_to_empty(self):
        """Тест что отсутствующие типы ответов заменяются пустой строкой."""
        feedbacks = [
            FeedbackInput(
                feedback_id=1,
                year=2025,
                answers=AnswerTexts(personal="Only vibe"),
            )
        ]

        result = self.builder.build_batch_prompt(
            feedbacks=feedbacks,
            stage="stage1",
            system_prompt="System",
            user_template="{feedbacks}",
        )

        content = result.messages[1]["content"]
        parsed = json.loads(content)

        assert parsed[0]["answers"]["praise"] == ""
        assert parsed[0]["answers"]["problem"] == ""
        assert parsed[0]["answers"]["solution"] == ""
        assert parsed[0]["answers"]["proposal"] == ""

    def test_build_user_content_empty_answers(self):
        """Тест форматирования с пустыми ответами."""
        feedbacks = [
            FeedbackInput(
                feedback_id=1,
                year=2025,
                answers=AnswerTexts(),
            )
        ]

        result = self.builder.build_batch_prompt(
            feedbacks=feedbacks,
            stage="stage1",
            system_prompt="System",
            user_template="Feedbacks: {feedbacks}",
        )

        assert "Feedbacks:" in result.messages[1]["content"]

    def test_build_batch_prompt_includes_year(self):
        """Тест что год включается в данные."""
        feedbacks = [
            FeedbackInput(
                feedback_id=1,
                year=2024,
                answers=AnswerTexts(personal="Test"),
            )
        ]

        result = self.builder.build_batch_prompt(
            feedbacks=feedbacks,
            stage="stage1",
            system_prompt="System",
            user_template="{feedbacks}",
        )

        content = result.messages[1]["content"]
        parsed = json.loads(content)
        assert parsed[0]["year"] == 2024
