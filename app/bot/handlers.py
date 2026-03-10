"""
Обработчики команд и сообщений Telegram бота.

Содержит все обработчики для команд бота (/help, /sources, /feedback_<id>)
и обработчик вопросов пользователей через RAG.

Variables:
    HELP_TEXT: Текст справки для пользователей.
    FEEDBACK_NOT_FOUND: Сообщение об отсутствии отзыва.
    NO_SOURCES: Сообщение об отсутствии источников.
"""

import re

from aiogram import Bot, F, Router
from aiogram.enums import ParseMode
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from app.api import metrics as app_metrics
from app.bot.context import ConversationContext
from app.core.config import get_app_settings, get_settings
from app.core.logging import get_logger
from app.db.database import get_session_maker
from app.db.repositories import ChunkRepository, RawFeedbackRepository
from app.llm.exceptions import (
    LLMAuthenticationError,
    LLMBalanceError,
    LLMConnectionError,
    LLMRateLimitError,
    LLMServerError,
)
from app.services.rag import RagService
from app.utils.error_messages import get_error_message

logger = get_logger(__name__)

# Создаем роутер
router = Router()

# Инициализируем настройки
settings = get_settings()
app_settings = get_app_settings()

# Инициализируем сервисы
rag_service = RagService()
conversation_context = ConversationContext(settings.redis_url)

# Тексты сообщений
HELP_TEXT = """
Я — бот для анализа отзывов с фестиваля «Бессонница».

Команды:
/help — показать эту справку
/sources — показать источники последнего ответа
/feedback_<id> — показать полный отзыв по ID
/topics — показать все темы
/topic_praise — темы в похвале
/topic_problems — темы в проблемах
/topic_ideas — темы в идеях
/topic_philosophy — темы в философии

Вы можете задавать вопросы в свободной форме, например:
— «Что больше всего понравилось гостям?»
— «Какие проблемы с дорогами?»
— «Что говорят о еде?»
"""

FEEDBACK_NOT_FOUND = "Отзыв с таким ID не найден."
NO_SOURCES = "Я ещё не отвечал на ваши вопросы."


class FeedbackStates:
    """Класс для определения состояний FSM (Finite State Machine)."""

    waiting_for_question = "waiting_for_question"


@router.message(Command("start"))
async def cmd_start(message: Message) -> None:
    """
    Обработчик команды /start.

    Отправляет приветственное сообщение со справкой.

    Args:
        message: Входящее сообщение от пользователя.
    """
    await message.answer(
        "Привет! Я бот для анализа отзывов с фестиваля «Бессонница».\n\n" + HELP_TEXT
    )


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    """
    Обработчик команды /help.

    Отправляет текст справки.

    Args:
        message: Входящее сообщение от пользователя.
    """
    await message.answer(HELP_TEXT)


@router.message(Command("sources"))
async def cmd_sources(message: Message) -> None:
    """
    Обработчик команды /sources.

    Показывает ID отзывов, которые были использованы
    в последнем ответе бота.

    Args:
        message: Входящее сообщение от пользователя.
    """
    user_id = message.from_user.id

    # Получаем ID чанков из последнего ответа
    sources = await conversation_context.get_last_sources(user_id)

    if not sources:
        await message.answer(NO_SOURCES)
        return

    # Получаем ID уникальных отзывов
    feedback_ids: set = set()

    async with get_session_maker()() as session:
        chunk_repo = ChunkRepository(session)

        for chunk_id in sources:
            chunk = await chunk_repo.get_by_id(chunk_id)
            if chunk:
                feedback_ids.add(chunk.raw_feedback_id)

    if not feedback_ids:
        await message.answer("Не удалось найти связанные отзывы.")
        return

    # Формируем ответ
    response = "Источники последнего ответа:\n\n"
    for fb_id in sorted(feedback_ids):
        response += f"• /feedback_{fb_id}\n"

    await message.answer(response)


@router.message(F.text.regexp(r"^/feedback_(\d+)$"))
async def cmd_feedback(message: Message) -> None:
    """
    Обработчик команды просмотра отзыва по ID.

    Ожидает формат /feedback_<id> и отображает
    полную информацию об отзыве.

    Args:
        message: Входящее сообщение от пользователя.
    """
    match = re.match(r"^/feedback_(\d+)$", message.text)
    if not match:
        return

    feedback_id = int(match.group(1))

    async with get_session_maker()() as session:
        feedback_repo = RawFeedbackRepository(session)
        feedback = await feedback_repo.get_by_id(feedback_id)

    if not feedback:
        await message.answer(FEEDBACK_NOT_FOUND)
        return

    # Формируем ответ
    response = f"Отзыв #{feedback.id} (год: {feedback.year})\n\n"
    response += f"Возраст: {feedback.age or 'не указан'}\n"
    response += f"Сфера: {feedback.job_field or 'не указана'}\n"
    response += f"Позиция: {feedback.position or 'не указана'}\n\n"

    answers = feedback.answers
    for question, answer in answers.items():
        if answer and answer.strip():
            response += f"Вопрос: {question}\n"
            response += f"Ответ: {answer}\n\n"

    await message.answer(response)


def render_scale(sentiment: float) -> str:
    """Рендерит шкалу сентимента из 7 символов.

    Args:
        sentiment: Значение сентимента от -1 до 1.

    Returns:
        Строка из 7 символов: emoji + 6 dashes, позиция emoji зависит от сентимента.
    """
    scale_positions = 6

    position = round((sentiment + 1) * 3)
    position = max(0, min(scale_positions, position))

    if sentiment < -0.05:
        emoji = "🔴"
    elif sentiment > 0.05:
        emoji = "🟢"
    else:
        emoji = "⚪"

    dashes_before = position
    dashes_after = scale_positions - position

    return "─" * dashes_before + emoji + "─" * dashes_after


TOPIC_WIDTH = 25
MAX_TOPICS_PER_MESSAGE = 15


async def format_topics_message(
    topics: list[dict],
    include_sentiment: bool = False,
    show_scale: bool = True,
    show_breakdown: bool = True,
    limit: int = MAX_TOPICS_PER_MESSAGE,
) -> str:
    """Форматирует список тем для вывода в боте.

    Args:
        topics: Список тем с данными.
        include_sentiment: Включать ли медианный сентимент (для похвалы/проблем).
        show_scale: Показывать ли шкалу сентимента.
        show_breakdown: Показывать ли разбивку по типам.
        limit: Максимальное количество тем для отображения.

    Returns:
        Отформатированная строка для вывода.
    """
    if not topics:
        return "Нет данных"

    total_topics = len(topics)
    total_mentions = sum(t.get("total", t.get("count", 0)) for t in topics)
    display_topics = topics[:limit]
    remaining = total_topics - limit

    lines = []
    lines.append(f"Всего тем: <b>{total_topics}</b>")
    lines.append(f"Всего упоминаний: <b>{total_mentions}</b>")
    lines.append("")

    for topic in display_topics:
        topic_name = topic["topic"]
        total = topic.get("total", topic.get("count", 0))

        if show_scale and include_sentiment:
            sentiment = topic.get("median_sentiment", 0)
            scale = render_scale(sentiment)
            lines.append(f"{scale} {topic_name} <b>{total}</b> med={sentiment:>+.2f}")
        elif show_scale:
            total_sentiment = topic.get("total_median_sentiment", 0)
            scale = render_scale(total_sentiment)
            lines.append(
                f"{scale} {topic_name} <b>{total}</b> "
                f"(👏 {topic['praise']}, 😡 {topic['problems']}, 💡 {topic['ideas']}, 🤔 {topic['philosophy']})"
            )
        elif show_breakdown and "praise" in topic:
            lines.append(
                f"{topic_name} <b>{total}</b> "
                f"(👏 {topic['praise']}, 😡 {topic['problems']}, 💡 {topic['ideas']}, 🤔 {topic['philosophy']})"
            )
        else:
            lines.append(f"{topic_name} <b>{total}</b>")

    if remaining > 0:
        lines.append("")
        lines.append(f"<i>... и ещё {remaining} тем</i>")

    if show_scale:
        lines.append("")
        lines.append("Легенда: 🔴 негатив  ⚪ нейтрально  🟢 позитив")
        lines.append("         👏 похвала  😡 проблема  💡 идея  🤔 философия")

    return "\n".join(lines)


@router.message(Command("topics"))
async def cmd_topics(message: Message) -> None:
    """Обработчик команды /topics.

    Показывает список всех тем с разбивкой по типам.
    """
    async with get_session_maker()() as session:
        chunk_repo = ChunkRepository(session)
        topics = await chunk_repo.get_topics_summary()

    result = await format_topics_message(topics, show_scale=False, show_breakdown=True)
    await message.answer(f"Все темы:\n\n{result}", parse_mode=ParseMode.HTML)


@router.message(Command("topic_praise"))
async def cmd_topic_praise(message: Message) -> None:
    """Обработчик команды /topic_praise.

    Показывает темы только из похвалы.
    """
    async with get_session_maker()() as session:
        chunk_repo = ChunkRepository(session)
        topics = await chunk_repo.get_topics_by_chunk_type("похвала")

    result = await format_topics_message(topics, include_sentiment=True)
    await message.answer(f"Темы в похвале:\n\n{result}", parse_mode=ParseMode.HTML)


@router.message(Command("topic_problems"))
async def cmd_topic_problems(message: Message) -> None:
    """Обработчик команды /topic_problems.

    Показывает темы только из проблем.
    """
    async with get_session_maker()() as session:
        chunk_repo = ChunkRepository(session)
        topics = await chunk_repo.get_topics_by_chunk_type("проблема")

    result = await format_topics_message(topics, include_sentiment=True)
    await message.answer(f"Темы в проблемах:\n\n{result}", parse_mode=ParseMode.HTML)


@router.message(Command("topic_ideas"))
async def cmd_topic_ideas(message: Message) -> None:
    """Обработчик команды /topic_ideas.

    Показывает темы только из идей.
    """
    async with get_session_maker()() as session:
        chunk_repo = ChunkRepository(session)
        topics = await chunk_repo.get_topics_by_chunk_type("идея")

    result = await format_topics_message(topics, include_sentiment=False, show_scale=False)
    await message.answer(f"Темы в идеях:\n\n{result}", parse_mode=ParseMode.HTML)


@router.message(Command("topic_philosophy"))
async def cmd_topic_philosophy(message: Message) -> None:
    """Обработчик команды /topic_philosophy.

    Показывает темы только из философии.
    """
    async with get_session_maker()() as session:
        chunk_repo = ChunkRepository(session)
        topics = await chunk_repo.get_topics_by_chunk_type("философия")

    result = await format_topics_message(topics, include_sentiment=False, show_scale=False)
    await message.answer(f"Темы в философии:\n\n{result}", parse_mode=ParseMode.HTML)


@router.message()
async def handle_question(message: Message, state: FSMContext) -> None:
    """
    Обработчик текстовых сообщений (вопросов пользователя).

    Использует RAG для поиска релевантных чанков
    и генерации ответа через LLM.

    Args:
        message: Входящее сообщение от пользователя.
        state: Состояние FSM.
    """
    # Игнорируем команды
    if message.text and message.text.startswith("/"):
        return

    user_id = message.from_user.id
    question = message.text

    logger.info("user_question", user_id=user_id, question=question)

    # Получаем историю разговора
    history = await conversation_context.get_history(user_id)

    try:
        # Получаем ответ через RAG
        answer, chunk_ids = await rag_service.answer_question(
            question=question,
            conversation_history=history,
        )

        # Сохраняем в историю
        await conversation_context.add_message(user_id, question, answer)
        # Сохраняем источники
        await conversation_context.set_last_sources(user_id, chunk_ids)

        # Отправляем ответ
        await message.answer(answer)

        logger.info("answer_sent", user_id=user_id, chunk_count=len(chunk_ids))

    except LLMBalanceError:
        error_message = get_error_message("llm", "balance_error")
        await message.answer(error_message)
        logger.warning("llm_balance_error", user_id=user_id)
        app_metrics.increment_llm_error("balance")

    except LLMRateLimitError:
        error_message = get_error_message("llm", "rate_limit_error")
        await message.answer(error_message)
        logger.warning("llm_rate_limit_error", user_id=user_id)
        app_metrics.increment_llm_error("rate_limit")

    except LLMAuthenticationError:
        error_message = get_error_message("llm", "auth_error")
        await message.answer(error_message)
        logger.error("llm_auth_error", user_id=user_id)
        app_metrics.increment_llm_error("auth")

    except LLMServerError:
        error_message = get_error_message("llm", "server_error")
        await message.answer(error_message)
        logger.error("llm_server_error", user_id=user_id)
        app_metrics.increment_llm_error("server")

    except LLMConnectionError:
        error_message = get_error_message("llm", "connection_error")
        await message.answer(error_message)
        logger.error("llm_connection_error", user_id=user_id)
        app_metrics.increment_llm_error("connection")

    except Exception as e:
        error_message = get_error_message("llm", "generic_error")
        await message.answer(error_message)
        logger.error("answer_error", user_id=user_id, error=str(e))
        app_metrics.increment_llm_error("other")


def get_bot() -> Bot:
    """
    Создает и возвращает экземпляр Telegram бота.

    Returns:
        Bot: Настроенный экземпляр бота.
    """
    return Bot(token=settings.telegram_bot_token)


def get_router() -> Router:
    """
    Возвращает роутер с зарегистрированными обработчиками.

    Returns:
        Router: Настроенный роутер.
    """
    return router
