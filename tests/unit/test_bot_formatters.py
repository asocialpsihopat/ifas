"""Tests for bot formatters (render_scale, format_topics_message, escape_html, send_long_message, handle_question)."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from aiogram.enums import ParseMode
from aiogram.types import Message
from app.bot.handlers import (
    escape_html,
    format_topics_message,
    format_topic_details_message,
    render_scale,
    send_long_message,
    handle_question,
    get_rag_service,
    get_conversation_context,
)


class TestEscapeHtml:
    """Tests for escape_html function."""

    def test_escape_less_than(self):
        """Escape < character."""
        assert escape_html("<3") == "&lt;3"
        assert escape_html("a < b") == "a &lt; b"

    def test_escape_greater_than(self):
        """Escape > character."""
        assert escape_html("a > b") == "a &gt; b"
        assert escape_html("100>90") == "100&gt;90"

    def test_escape_ampersand(self):
        """Escape & character."""
        assert escape_html("Tom & Jerry") == "Tom &amp; Jerry"
        assert escape_html("a & b & c") == "a &amp; b &amp; c"

    def test_escape_all_combined(self):
        """Escape all special characters."""
        assert escape_html("<div>Hello & World</div>") == "&lt;div&gt;Hello &amp; World&lt;/div&gt;"

    def test_no_escape_needed(self):
        """Text without special characters."""
        assert escape_html("Hello World") == "Hello World"
        assert escape_html("12345") == "12345"

    def test_empty_string(self):
        """Empty string handling."""
        assert escape_html("") == ""

    def test_telegram_html_tags_preserved(self):
        """Our own HTML tags should not be double-escaped - we apply escape_html only to user text."""
        # This test ensures we understand the design: escape_html is applied to user text only
        # System HTML tags like <b>, </b> are added after escaping
        user_text = "Hello <3"
        escaped = escape_html(user_text)
        system_message = f"<b>{escaped}</b>"
        assert system_message == "<b>Hello &lt;3</b>"


class TestRenderScale:
    """Tests for render_scale function."""

    def test_render_scale_length_always_7(self):
        """Длина всегда ровно 7 символов."""
        test_values = [-1.0, -0.67, -0.33, 0.0, 0.33, 0.67, 1.0]
        for sentiment in test_values:
            result = render_scale(sentiment)
            assert len(result) == 7, f"sentiment={sentiment}, result={result!r}, len={len(result)}"

    def test_render_scale_negative_left(self):
        """Для -1.0 emoji в начале (слева)."""
        result = render_scale(-1.0)
        assert result[0] == "🔴"
        assert result[-1] == "─"

    def test_render_scale_near_negative_left(self):
        """Для -0.67 emoji слева от центра."""
        result = render_scale(-0.67)
        assert result[0] == "─"
        assert result[1] == "🔴"

    def test_render_scale_neutral_center(self):
        """Для 0.0 emoji в середине."""
        result = render_scale(0.0)
        assert result[3] == "⚪"
        assert result[0] == "─"
        assert result[-1] == "─"

    def test_render_scale_near_positive_right(self):
        """Для 0.67 emoji справа от центра."""
        result = render_scale(0.67)
        assert result[-1] == "─"
        assert result[-2] == "🟢"

    def test_render_scale_positive_right(self):
        """Для 1.0 emoji в конце (справа)."""
        result = render_scale(1.0)
        assert result[-1] == "🟢"
        assert result[0] == "─"

    def test_render_scale_negative_emoji(self):
        """Отрицательный сентимент использует красный emoji."""
        for sentiment in [-1.0, -0.8, -0.3, -0.1]:
            result = render_scale(sentiment)
            assert "🔴" in result
            assert "🟢" not in result

    def test_render_scale_positive_emoji(self):
        """Положительный сентимент использует зелёный emoji."""
        for sentiment in [1.0, 0.8, 0.3, 0.1]:
            result = render_scale(sentiment)
            assert "🟢" in result
            assert "🔴" not in result

    def test_render_scale_neutral_emoji(self):
        """Нейтральный сентимент использует белый emoji."""
        for sentiment in [0.0]:
            result = render_scale(sentiment)
            assert "⚪" in result


@pytest.fixture
def mock_settings():
    """Mock app settings with emojis."""
    mock = MagicMock()
    mock.emojis = {
        "praise": "👏",
        "problem": "😡",
        "proposal": "💡",
        "solution": "💭",
        "vibe": "✨",
        "first_time_yes": "🌟",
        "first_time_no": "🔄",
    }
    mock.telegram = {
        "max_topics_per_message": 50,
        "scale_positions": 6,
    }
    return mock


@pytest.mark.asyncio
class TestFormatTopicsMessage:
    """Tests for format_topics_message function."""

    async def test_format_topics_with_parentheses(self, mock_settings):
        """Скобки вокруг разбивки по типам."""
        topics = [
            {
                "topic": "Тест",
                "total": 4,
                "praise": 0,
                "problem": 1,
                "proposal": 0,
                "solution": 0,
                "vibe": 3,
                "total_median_sentiment": 0.5,
            },
        ]
        with patch("app.bot.handlers.get_app_settings", return_value=mock_settings):
            result = await format_topics_message(topics)
        assert "(👏 0; 😡 1; 💭 0; 💡 0; ✨ 3)" in result

    async def test_format_topics_header(self, mock_settings):
        """Заголовок с общим количеством тем и упоминаний."""
        topics = [
            {
                "topic": "Тема1",
                "total": 10,
                "praise": 5,
                "problem": 3,
                "proposal": 2,
                "solution": 0,
                "vibe": 0,
                "total_median_sentiment": 0.5,
            },
            {
                "topic": "Тема2",
                "total": 5,
                "praise": 2,
                "problem": 1,
                "proposal": 1,
                "solution": 0,
                "vibe": 1,
                "total_median_sentiment": -0.3,
            },
        ]
        with patch("app.bot.handlers.get_app_settings", return_value=mock_settings):
            result = await format_topics_message(topics)
        assert "Всего тем: <b>2</b>" in result
        assert "Всего упоминаний: <b>15</b>" in result

    async def test_format_topics_legend(self, mock_settings):
        """Легенда в конце вывода (только когда show_scale=True)."""
        topics = [
            {
                "topic": "Тема",
                "total": 1,
                "praise": 1,
                "problem": 0,
                "proposal": 0,
                "solution": 0,
                "vibe": 0,
                "total_median_sentiment": 0.0,
            },
        ]
        with patch("app.bot.handlers.get_app_settings", return_value=mock_settings):
            result = await format_topics_message(topics)
        assert "Легенда:" in result
        assert "🔴 негатив" in result
        assert "⚪ нейтрально" in result
        assert "🟢 позитив" in result

    async def test_format_topics_no_legend_when_scale_hidden(self, mock_settings):
        """Легенда НЕ показывается когда show_scale=False."""
        topics = [
            {
                "topic": "Идея",
                "total": 3,
                "praise": 0,
                "problem": 0,
                "proposal": 3,
                "solution": 0,
                "vibe": 0,
            },
        ]
        with patch("app.bot.handlers.get_app_settings", return_value=mock_settings):
            result = await format_topics_message(topics, show_scale=False)
        assert "Легенда:" not in result

    async def test_format_topics_empty(self, mock_settings):
        """Пустой список тем."""
        with patch("app.bot.handlers.get_app_settings", return_value=mock_settings):
            result = await format_topics_message([])
        assert result == "Нет данных"

    async def test_format_topics_limit(self, mock_settings):
        """Лимит количества тем."""
        topics = [
            {
                "topic": f"Тема{i}",
                "total": 1,
                "praise": 0,
                "problem": 0,
                "proposal": 0,
                "solution": 0,
                "vibe": 0,
                "total_median_sentiment": 0.0,
            }
            for i in range(20)
        ]
        with patch("app.bot.handlers.get_app_settings", return_value=mock_settings):
            result = await format_topics_message(topics, limit=5)
        assert "и ещё 15 тем" in result

    async def test_format_topics_with_sentiment(self, mock_settings):
        """Формат с шкалой сентимента для похвалы/проблем."""
        topics = [
            {"topic": "Проблема", "total": 5, "median_sentiment": -0.65},
        ]
        with patch("app.bot.handlers.get_app_settings", return_value=mock_settings):
            result = await format_topics_message(topics, include_sentiment=True)
        assert "Проблема" in result
        assert "🔴" in result

    async def test_format_topics_no_scale(self, mock_settings):
        """Формат без шкалы для идей/философии."""
        topics = [
            {
                "topic": "Идея",
                "total": 3,
                "praise": 0,
                "problem": 0,
                "proposal": 3,
                "solution": 0,
                "vibe": 0,
            },
        ]
        with patch("app.bot.handlers.get_app_settings", return_value=mock_settings):
            result = await format_topics_message(topics, show_scale=False)
        assert "Идея" in result
        assert "<b>3</b>" in result
        assert "med=" not in result

    async def test_format_topics_escapes_html_in_topic_name(self, mock_settings):
        """HTML-символы в названии темы экранируются."""
        topics = [
            {"topic": "Test <3", "total": 1, "median_sentiment": 0.0},
        ]
        with patch("app.bot.handlers.get_app_settings", return_value=mock_settings):
            result = await format_topics_message(topics, include_sentiment=True)
        assert "&lt;3" in result
        assert "<3" not in result

    async def test_format_topics_escapes_html_in_topic_name_no_scale(self, mock_settings):
        """Экранирование HTML в названии темы без шкалы."""
        topics = [
            {
                "topic": "a > b",
                "total": 2,
                "praise": 2,
                "problem": 0,
                "proposal": 0,
                "solution": 0,
                "vibe": 0,
            },
        ]
        with patch("app.bot.handlers.get_app_settings", return_value=mock_settings):
            result = await format_topics_message(topics, show_scale=False)
        assert "&gt;" in result
        assert "a > b" not in result


@pytest.mark.asyncio
class TestFormatTopicDetailsMessage:
    """Tests for format_topic_details_message function."""

    async def test_escapes_html_in_chunk_text(self, mock_settings):
        """HTML в тексте чанка экранируется."""
        chunks = [
            {
                "chunk_type": "praise",
                "sentiment": 0.5,
                "feedback_id": "123",
                "text": "Love <3 this festival",
            },
        ]
        with patch("app.bot.handlers.get_app_settings", return_value=mock_settings):
            result = await format_topic_details_message(
                topic_name="Test", chunks=chunks, total_count=1, unique_feedbacks=1
            )
        assert "&lt;3" in result
        assert "<3" not in result

    async def test_escapes_html_in_topic_name(self, mock_settings):
        """HTML в названии темы экранируется."""
        chunks = [
            {
                "chunk_type": "problem",
                "sentiment": -0.5,
                "feedback_id": "456",
                "text": "Some problem",
            },
        ]
        with patch("app.bot.handlers.get_app_settings", return_value=mock_settings):
            result = await format_topic_details_message(
                topic_name="Bug <script>", chunks=chunks, total_count=1, unique_feedbacks=1
            )
        assert "&lt;script&gt;" in result
        assert "<script>" not in result

    async def test_shows_chunk_details(self, mock_settings):
        """Показывает детали чанков с эмодзи и шкалой."""
        chunks = [
            {
                "chunk_type": "praise",
                "sentiment": 0.8,
                "feedback_id": "789",
                "text": "Great job!",
            },
        ]
        with patch("app.bot.handlers.get_app_settings", return_value=mock_settings):
            result = await format_topic_details_message(
                topic_name="Praise", chunks=chunks, total_count=1, unique_feedbacks=1
            )
        assert "🟢" in result  # positive sentiment
        assert "👏" in result  # praise emoji
        assert "/feedback_789" in result
        assert "Great job!" in result

    async def test_empty_chunks(self, mock_settings):
        """Пустой список чанков."""
        with patch("app.bot.handlers.get_app_settings", return_value=mock_settings):
            result = await format_topic_details_message(
                topic_name="Empty", chunks=[], total_count=0, unique_feedbacks=0
            )
        assert "Тема «Empty» не найдена." in result


@pytest.mark.asyncio
class TestSendLongMessage:
    """Tests for send_long_message function."""

    async def test_short_message_no_split(self, mock_settings):
        """Короткое сообщение не разбивается."""
        message = MagicMock(spec=Message)
        message.answer = AsyncMock()

        with patch("app.bot.handlers.get_app_settings", return_value=mock_settings):
            await send_long_message(message, "Short message")

        message.answer.assert_called_once()
        assert "Short message" in message.answer.call_args[0][0]

    async def test_long_message_splits(self, mock_settings):
        """Длинное сообщение разбивается на части."""
        mock_settings.telegram = {"max_message_length": 20}
        message = MagicMock(spec=Message)
        message.answer = AsyncMock()

        long_text = "Line 1\nLine 2\nLine 3\nLine 4\nLine 5"
        with patch("app.bot.handlers.get_app_settings", return_value=mock_settings):
            await send_long_message(message, long_text)

        assert message.answer.call_count > 1

    async def test_html_detection_no_tags(self, mock_settings):
        """Без HTML-тегов parse_mode=None."""
        message = MagicMock(spec=Message)
        message.answer = AsyncMock()

        with patch("app.bot.handlers.get_app_settings", return_value=mock_settings):
            await send_long_message(message, "No tags here")

        assert message.answer.call_args[1].get("parse_mode") is None

    async def test_html_detection_with_tags(self, mock_settings):
        """С HTML-тегами parse_mode=HTML."""
        message = MagicMock(spec=Message)
        message.answer = AsyncMock()

        with patch("app.bot.handlers.get_app_settings", return_value=mock_settings):
            await send_long_message(message, "<b>Bold</b> text")

        assert message.answer.call_args[1].get("parse_mode") == ParseMode.HTML

    async def test_html_detection_false_positive(self, mock_settings):
        """Символы < > без тегов не включают HTML."""
        message = MagicMock(spec=Message)
        message.answer = AsyncMock()

        with patch("app.bot.handlers.get_app_settings", return_value=mock_settings):
            await send_long_message(message, "3 < 5 and 5 > 3")

        assert message.answer.call_args[1].get("parse_mode") is None


@pytest.mark.asyncio
class TestCommandHandlers:
    """Tests for command handlers (cmd_topics, cmd_topic_praises, etc.)."""

    async def test_cmd_topics(self, mock_settings):
        """Команда /topics вызывает format_topics_message."""
        from app.bot.handlers import cmd_topics

        message = MagicMock(spec=Message)
        message.answer = AsyncMock()
        message.text = "/topics"

        mock_session = AsyncMock()
        mock_repo = MagicMock()
        mock_repo.get_topics_summary = AsyncMock(return_value=([], 0))

        # Mock get_session_maker()() to return context manager
        mock_session_ctx = MagicMock()
        mock_session_ctx.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session_ctx.__aexit__ = AsyncMock(return_value=False)

        mock_get_session_maker = MagicMock(return_value=lambda: mock_session_ctx)

        with (
            patch("app.bot.handlers.get_app_settings", return_value=mock_settings),
            patch("app.bot.handlers.get_session_maker", mock_get_session_maker),
            patch("app.bot.handlers.TopicRepository", return_value=mock_repo),
        ):
            await cmd_topics(message)

        message.answer.assert_called_once()

    async def test_cmd_topic_praises(self, mock_settings):
        """Команда /topic_praises вызывает format_topics_message."""
        from app.bot.handlers import cmd_topic_praises

        message = MagicMock(spec=Message)
        message.answer = AsyncMock()
        message.text = "/topic_praises"

        mock_session = AsyncMock()
        mock_repo = MagicMock()
        mock_repo.get_topics_by_chunk_type = AsyncMock(return_value=([], 0))

        mock_session_ctx = MagicMock()
        mock_session_ctx.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session_ctx.__aexit__ = AsyncMock(return_value=False)

        mock_get_session_maker = MagicMock(return_value=lambda: mock_session_ctx)

        with (
            patch("app.bot.handlers.get_app_settings", return_value=mock_settings),
            patch("app.bot.handlers.get_session_maker", mock_get_session_maker),
            patch("app.bot.handlers.TopicRepository", return_value=mock_repo),
        ):
            await cmd_topic_praises(message)

        message.answer.assert_called_once()

    async def test_cmd_feedback_found(self, mock_settings):
        """Команда /feedback_123 находит отзыв."""
        from app.bot.handlers import cmd_feedback

        message = MagicMock(spec=Message)
        message.answer = AsyncMock()
        message.text = "/feedback_123"
        message.from_user = MagicMock()
        message.from_user.id = 123

        mock_feedback = MagicMock()
        mock_feedback.id = 123
        mock_feedback.year = 2025
        mock_feedback.age = "25"
        mock_feedback.occupation = "IT"
        mock_feedback.position = "Dev"
        mock_feedback.first_time = True
        mock_feedback.willing_to_help = True

        mock_session = AsyncMock()
        mock_feedback_repo = MagicMock()
        mock_feedback_repo.get_by_id = AsyncMock(return_value=mock_feedback)
        mock_feedback_answer_repo = MagicMock()
        mock_feedback_answer_repo.get_by_feedback_id = AsyncMock(return_value=[])

        mock_session_ctx = MagicMock()
        mock_session_ctx.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session_ctx.__aexit__ = AsyncMock(return_value=False)

        mock_get_session_maker = MagicMock(return_value=lambda: mock_session_ctx)

        with (
            patch("app.bot.handlers.get_session_maker", mock_get_session_maker),
            patch("app.db.repositories.FeedbackRepository", return_value=mock_feedback_repo),
            patch(
                "app.db.repositories.FeedbackAnswerRepository",
                return_value=mock_feedback_answer_repo,
            ),
        ):
            await cmd_feedback(message)

        message.answer.assert_called_once()

    async def test_cmd_feedback_not_found(self, mock_settings):
        """Команда /feedback_999 не находит отзыв."""
        from app.bot.handlers import cmd_feedback

        message = MagicMock(spec=Message)
        message.answer = AsyncMock()
        message.text = "/feedback_999"

        mock_session = AsyncMock()
        mock_feedback_repo = MagicMock()
        mock_feedback_repo.get_by_id = AsyncMock(return_value=None)

        mock_session_ctx = MagicMock()
        mock_session_ctx.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session_ctx.__aexit__ = AsyncMock(return_value=False)

        mock_get_session_maker = MagicMock(return_value=lambda: mock_session_ctx)

        with (
            patch("app.bot.handlers.get_session_maker", mock_get_session_maker),
            patch("app.db.repositories.FeedbackRepository", return_value=mock_feedback_repo),
        ):
            await cmd_feedback(message)

        message.answer.assert_called_once()
        assert "не найден" in message.answer.call_args[0][0]


@pytest.mark.asyncio
class TestHandleQuestion:
    """Tests for handle_question function."""

    async def test_handle_question_success(self, mock_settings):
        """Успешная обработка вопроса."""
        from app.bot.handlers import handle_question

        message = MagicMock(spec=Message)
        message.answer = AsyncMock()
        message.text = "What is IFAS?"
        message.from_user = MagicMock()
        message.from_user.id = 12345

        state = MagicMock()

        mock_rag = MagicMock()
        mock_rag.answer_question = AsyncMock(return_value=("IFAS is a system", [1, 2, 3]))

        mock_context = MagicMock()
        mock_context.get_history = AsyncMock(return_value=[])
        mock_context.add_message = AsyncMock()
        mock_context.set_last_sources = AsyncMock()

        with (
            patch("app.bot.handlers.get_rag_service", return_value=mock_rag),
            patch("app.bot.handlers.get_conversation_context", return_value=mock_context),
        ):
            await handle_question(message, state)

        message.answer.assert_called_once_with("IFAS is a system")
        mock_rag.answer_question.assert_called_once()
        mock_context.add_message.assert_called_once_with(12345, "What is IFAS?", "IFAS is a system")
        mock_context.set_last_sources.assert_called_once_with(12345, [1, 2, 3])

    async def test_handle_question_ignores_commands(self, mock_settings):
        """Игнорирует команды (сообщения, начинающиеся с /)."""
        from app.bot.handlers import handle_question

        message = MagicMock(spec=Message)
        message.answer = AsyncMock()
        message.text = "/start"
        message.from_user = MagicMock()
        message.from_user.id = 12345

        state = MagicMock()

        await handle_question(message, state)

        message.answer.assert_not_called()

    async def test_handle_question_llm_balance_error(self, mock_settings):
        """Обработка ошибки LLMBalanceError."""
        from app.bot.handlers import handle_question
        from app.llm.exceptions import LLMBalanceError

        message = MagicMock(spec=Message)
        message.answer = AsyncMock()
        message.text = "Test question"
        message.from_user = MagicMock()
        message.from_user.id = 12345

        state = MagicMock()

        mock_rag = MagicMock()
        mock_rag.answer_question = AsyncMock(side_effect=LLMBalanceError("Insufficient balance"))

        mock_context = MagicMock()
        mock_context.get_history = AsyncMock(return_value=[])

        with (
            patch("app.bot.handlers.get_rag_service", return_value=mock_rag),
            patch("app.bot.handlers.get_conversation_context", return_value=mock_context),
            patch("app.bot.handlers.get_error_message", return_value="Balance error"),
        ):
            await handle_question(message, state)

        message.answer.assert_called_once_with("Balance error")

    async def test_handle_question_llm_rate_limit_error(self, mock_settings):
        """Обработка ошибки LLMRateLimitError."""
        from app.bot.handlers import handle_question
        from app.llm.exceptions import LLMRateLimitError

        message = MagicMock(spec=Message)
        message.answer = AsyncMock()
        message.text = "Test question"
        message.from_user = MagicMock()
        message.from_user.id = 12345

        state = MagicMock()

        mock_rag = MagicMock()
        mock_rag.answer_question = AsyncMock(side_effect=LLMRateLimitError("Rate limited"))

        mock_context = MagicMock()
        mock_context.get_history = AsyncMock(return_value=[])

        with (
            patch("app.bot.handlers.get_rag_service", return_value=mock_rag),
            patch("app.bot.handlers.get_conversation_context", return_value=mock_context),
            patch("app.bot.handlers.get_error_message", return_value="Rate limit error"),
        ):
            await handle_question(message, state)

        message.answer.assert_called_once_with("Rate limit error")

    async def test_handle_question_llm_connection_error(self, mock_settings):
        """Обработка ошибки LLMConnectionError."""
        from app.bot.handlers import handle_question
        from app.llm.exceptions import LLMConnectionError

        message = MagicMock(spec=Message)
        message.answer = AsyncMock()
        message.text = "Test question"
        message.from_user = MagicMock()
        message.from_user.id = 12345

        state = MagicMock()

        mock_rag = MagicMock()
        mock_rag.answer_question = AsyncMock(side_effect=LLMConnectionError("Connection failed"))

        mock_context = MagicMock()
        mock_context.get_history = AsyncMock(return_value=[])

        with (
            patch("app.bot.handlers.get_rag_service", return_value=mock_rag),
            patch("app.bot.handlers.get_conversation_context", return_value=mock_context),
            patch("app.bot.handlers.get_error_message", return_value="Connection error"),
        ):
            await handle_question(message, state)

        message.answer.assert_called_once_with("Connection error")


@pytest.mark.asyncio
class TestCommandSources:
    """Tests for cmd_sources function."""

    async def test_cmd_sources_no_sources(self, mock_settings):
        """Команда /sources когда нет источников."""
        from app.bot.handlers import cmd_sources

        message = MagicMock(spec=Message)
        message.answer = AsyncMock()
        message.from_user = MagicMock()
        message.from_user.id = 12345

        mock_context = MagicMock()
        mock_context.get_last_sources = AsyncMock(return_value=[])

        with patch("app.bot.handlers.get_conversation_context", return_value=mock_context):
            await cmd_sources(message)

        message.answer.assert_called_once()
        # Check that NO_SOURCES message is sent
        assert "ещё не отвечал" in message.answer.call_args[0][0].lower()

    async def test_cmd_sources_with_sources(self, mock_settings):
        """Команда /sources когда есть источники."""
        from app.bot.handlers import cmd_sources

        message = MagicMock(spec=Message)
        message.answer = AsyncMock()
        message.from_user = MagicMock()
        message.from_user.id = 12345

        mock_context = MagicMock()
        mock_context.get_last_sources = AsyncMock(return_value=[1, 2, 3])

        # Mock chunk that will be returned by get_by_id
        mock_chunk = MagicMock()
        mock_chunk.feedback_id = 100

        # Mock the session and its execute method
        mock_result = MagicMock()
        mock_result.scalar_one_or_none = MagicMock(return_value=mock_chunk)

        mock_session = MagicMock()
        mock_session.execute = AsyncMock(return_value=mock_result)

        # Mock the session context manager
        mock_session_ctx = MagicMock()
        mock_session_ctx.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session_ctx.__aexit__ = AsyncMock(return_value=False)

        with (
            patch("app.bot.handlers.get_conversation_context", return_value=mock_context),
            patch("app.bot.handlers.get_session_maker", return_value=lambda: mock_session_ctx),
        ):
            await cmd_sources(message)

        message.answer.assert_called_once()
        # Check that the response contains feedback IDs
        assert "100" in message.answer.call_args[0][0]


@pytest.mark.asyncio
class TestCmdTopic:
    """Tests for cmd_topic and cmd_topic_underscore functions."""

    async def test_cmd_topic_found(self, mock_settings):
        """Тема найдена через /topic."""
        from app.bot.handlers import cmd_topic

        message = MagicMock(spec=Message)
        message.answer = AsyncMock()
        message.text = "/topic еда"

        mock_topic_repo = MagicMock()
        mock_topic_repo.get_topic_details = AsyncMock(
            return_value={
                "chunks": [
                    {
                        "text": "test",
                        "sentiment": 0.5,
                        "feedback_id": 1,
                        "id": 1,
                        "topic_name": "еда",
                    }
                ],
                "total_chunks": 1,
                "unique_feedbacks": 1,
            }
        )

        mock_session_ctx = MagicMock()
        mock_session_ctx.__aenter__ = AsyncMock(return_value=MagicMock())
        mock_session_ctx.__aexit__ = AsyncMock(return_value=False)

        with (
            patch("app.bot.handlers.get_session_maker", return_value=lambda: mock_session_ctx),
            patch("app.bot.handlers.TopicRepository", return_value=mock_topic_repo),
            patch("app.bot.handlers.format_topic_details_message", return_value="Formatted"),
            patch("app.bot.handlers.send_long_message", AsyncMock()),
        ):
            await cmd_topic(message)

        message.answer.assert_not_called()  # send_long_message is mocked

    async def test_cmd_topic_not_found(self, mock_settings):
        """Тема не найдена через /topic."""
        from app.bot.handlers import cmd_topic

        message = MagicMock(spec=Message)
        message.answer = AsyncMock()
        message.text = "/topic nonexistent"

        mock_topic_repo = MagicMock()
        mock_topic_repo.get_topic_details = AsyncMock(return_value={"chunks": []})

        mock_session_ctx = MagicMock()
        mock_session_ctx.__aenter__ = AsyncMock(return_value=MagicMock())
        mock_session_ctx.__aexit__ = AsyncMock(return_value=False)

        with (
            patch("app.bot.handlers.get_session_maker", return_value=lambda: mock_session_ctx),
            patch("app.bot.handlers.TopicRepository", return_value=mock_topic_repo),
        ):
            await cmd_topic(message)

        message.answer.assert_called_once()
        assert "не найдена" in message.answer.call_args[0][0]

    async def test_cmd_topic_underscore_found(self, mock_settings):
        """Тема найдена через /topic_еда."""
        from app.bot.handlers import cmd_topic_underscore

        message = MagicMock(spec=Message)
        message.answer = AsyncMock()
        message.text = "/topic_еда"

        mock_topic_repo = MagicMock()
        mock_topic_repo.get_topic_details = AsyncMock(
            return_value={
                "chunks": [
                    {
                        "text": "test",
                        "sentiment": 0.5,
                        "feedback_id": 1,
                        "id": 1,
                        "topic_name": "еда",
                    }
                ],
                "total_chunks": 1,
                "unique_feedbacks": 1,
            }
        )

        mock_session_ctx = MagicMock()
        mock_session_ctx.__aenter__ = AsyncMock(return_value=MagicMock())
        mock_session_ctx.__aexit__ = AsyncMock(return_value=False)

        with (
            patch("app.bot.handlers.get_session_maker", return_value=lambda: mock_session_ctx),
            patch("app.bot.handlers.TopicRepository", return_value=mock_topic_repo),
            patch("app.bot.handlers.format_topic_details_message", return_value="Formatted"),
            patch("app.bot.handlers.send_long_message", AsyncMock()),
        ):
            await cmd_topic_underscore(message)


@pytest.mark.asyncio
class TestHandleQuestionMoreErrors:
    """Additional error handling tests for handle_question."""

    async def test_handle_question_llm_auth_error(self, mock_settings):
        """Обработка ошибки LLMAuthenticationError."""
        from app.bot.handlers import handle_question
        from app.llm.exceptions import LLMAuthenticationError

        message = MagicMock(spec=Message)
        message.answer = AsyncMock()
        message.text = "Test question"
        message.from_user = MagicMock()
        message.from_user.id = 12345

        mock_rag = MagicMock()
        mock_rag.answer_question = AsyncMock(side_effect=LLMAuthenticationError("Auth failed"))

        mock_context = MagicMock()
        mock_context.get_history = AsyncMock(return_value=[])

        with (
            patch("app.bot.handlers.get_rag_service", return_value=mock_rag),
            patch("app.bot.handlers.get_conversation_context", return_value=mock_context),
            patch("app.bot.handlers.get_error_message", return_value="Auth error"),
        ):
            await handle_question(message, MagicMock())

        message.answer.assert_called_once_with("Auth error")

    async def test_handle_question_llm_server_error(self, mock_settings):
        """Обработка ошибки LLMServerError."""
        from app.bot.handlers import handle_question
        from app.llm.exceptions import LLMServerError

        message = MagicMock(spec=Message)
        message.answer = AsyncMock()
        message.text = "Test question"
        message.from_user = MagicMock()
        message.from_user.id = 12345

        mock_rag = MagicMock()
        mock_rag.answer_question = AsyncMock(side_effect=LLMServerError("Server error"))

        mock_context = MagicMock()
        mock_context.get_history = AsyncMock(return_value=[])

        with (
            patch("app.bot.handlers.get_rag_service", return_value=mock_rag),
            patch("app.bot.handlers.get_conversation_context", return_value=mock_context),
            patch("app.bot.handlers.get_error_message", return_value="Server error"),
        ):
            await handle_question(message, MagicMock())

        message.answer.assert_called_once_with("Server error")

    async def test_handle_question_generic_error(self, mock_settings):
        """Обработка непредвиденной ошибки."""
        from app.bot.handlers import handle_question

        message = MagicMock(spec=Message)
        message.answer = AsyncMock()
        message.text = "Test question"
        message.from_user = MagicMock()
        message.from_user.id = 12345

        mock_rag = MagicMock()
        mock_rag.answer_question = AsyncMock(side_effect=Exception("Unexpected"))

        mock_context = MagicMock()
        mock_context.get_history = AsyncMock(return_value=[])

        with (
            patch("app.bot.handlers.get_rag_service", return_value=mock_rag),
            patch("app.bot.handlers.get_conversation_context", return_value=mock_context),
            patch("app.bot.handlers.get_error_message", return_value="Generic error"),
        ):
            await handle_question(message, MagicMock())


@pytest.mark.asyncio
class TestCmdStart:
    """Tests for cmd_start (mutation-resistant)."""

    async def test_cmd_start_returns_welcome(self, mock_settings):
        """cmd_start sends welcome message with correct content."""
        from app.bot.handlers import cmd_start

        message = MagicMock(spec=Message)
        message.answer = AsyncMock()

        await cmd_start(message)

        message.answer.assert_called_once()
        call_args = message.answer.call_args
        # Check actual content (mutation-resistant)
        assert "Привет" in call_args[0][0]
        assert "Бессонница" in call_args[0][0]


@pytest.mark.asyncio
class TestCmdHelp:
    """Tests for cmd_help (mutation-resistant)."""

    async def test_cmd_help_returns_help(self, mock_settings):
        """cmd_help sends HELP_TEXT with correct content."""
        from app.bot.handlers import cmd_help

        message = MagicMock(spec=Message)
        message.answer = AsyncMock()

        await cmd_help(message)

        message.answer.assert_called_once()
        call_args = message.answer.call_args
        # Check actual content (mutation-resistant)
        full_text = call_args[0][0]
        assert "бот" in full_text.lower() or "Бот" in full_text
        assert "команд" in full_text.lower() or "помощ" in full_text.lower()


class TestLazyInit:
    """Tests for lazy initialization."""

    def test_get_rag_service_returns_instance(self):
        """get_rag_service returns a service instance."""
        from app.bot.handlers import get_rag_service

        service = get_rag_service()
        assert service is not None

    def test_get_conversation_context_returns_instance(self):
        """get_conversation_context returns a context instance."""
        from app.bot.handlers import get_conversation_context

        ctx = get_conversation_context()
        assert ctx is not None


@pytest.mark.asyncio
class TestEdgeCases:
    """Edge case tests for better coverage."""

    async def test_cmd_feedback_no_match(self, mock_settings):
        """No regex match for /feedback_ command."""
        from app.bot.handlers import cmd_feedback

        message = MagicMock(spec=Message)
        message.answer = AsyncMock()
        message.text = "/invalid_command"

        await cmd_feedback(message)

        # Should return early
        message.answer.assert_not_called()

    async def test_handle_question_none_text(self, mock_settings):
        """Handle None text in message."""
        from app.bot.handlers import handle_question

        message = MagicMock(spec=Message)
        message.answer = AsyncMock()
        message.text = None
        message.from_user = MagicMock()
        message.from_user.id = 12345

        mock_context = MagicMock()
        mock_context.get_history = AsyncMock(return_value=[])

        with patch("app.bot.handlers.get_conversation_context", return_value=mock_context):
            await handle_question(message, MagicMock())

        # Should process (None is handled)
        message.answer.assert_called_once()

    async def test_cmd_sources_no_feedbacks_found(self, mock_settings):
        """Chunks found but no feedbacks."""
        from app.bot.handlers import cmd_sources

        message = MagicMock(spec=Message)
        message.answer = AsyncMock()
        message.from_user = MagicMock()
        message.from_user.id = 12345

        mock_context = MagicMock()
        mock_context.get_last_sources = AsyncMock(return_value=[1, 2])

        # Mock chunk_repo.get_by_id returns None
        mock_chunk_repo = MagicMock()
        mock_chunk_repo.get_by_id = AsyncMock(return_value=None)

        mock_session_ctx = MagicMock()
        mock_session_ctx.__enter__ = AsyncMock(return_value=MagicMock())
        mock_session_ctx.__exit__ = AsyncMock(return_value=False)

        with (
            patch("app.bot.handlers.get_conversation_context", return_value=mock_context),
            patch("app.bot.handlers.get_session_maker", return_value=lambda: mock_session_ctx),
            patch("app.bot.handlers.ChunkRepository", return_value=mock_chunk_repo),
        ):
            await cmd_sources(message)

        message.answer.assert_called_once()
        assert "не удалось" in message.answer.call_args[0][0].lower()
