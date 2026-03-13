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

from app.utils.translit import to_cyrillic, to_latin

from app.api import metrics as app_metrics
from app.bot.context import ConversationContext
from app.core.config import get_app_settings, get_settings
from app.core.logging import get_logger
from app.db.database import get_session_maker
from app.db.repositories import ChunkRepository, FeedbackRepository, RawFeedbackRepository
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
/topic_praises — темы в похвале
/topic_problems — темы в проблемах
/topic_proposals — темы в предложениях
/topic_solutions — темы в решениях
/topic_philosophy — темы в философии
/topic <название> [тип] — детали темы
/topic_<название> — детали темы (альтернатива)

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
                feedback_ids.add(chunk.feedback_id)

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
        feedback_repo = FeedbackRepository(session)
        feedback = await feedback_repo.get_by_id(feedback_id)

    if not feedback:
        await message.answer(FEEDBACK_NOT_FOUND)
        return

    # Маппинг типов вопросов к тексту вопроса
    questions_map = {
        "philosophy": "Что такое «Бессонница» для вас?",
        "praises": "Что на «Бессоннице—2025» было сделано особенно круто? Кому хотелось бы сказать спасибо?",
        "problems": "Что на «Бессоннице—2025» вам категорически не понравилось? Что хотелось бы улучшить?",
        "solutions": "Есть ли у вас понимание, как именно можно решить обозначенные вами проблемы или претворить в жизнь новую идею?",
        "proposals": "Есть ли у вас новые идеи для фестиваля на следующий год?",
    }

    answer_order = ["philosophy", "praises", "problems", "solutions", "proposals"]

    response = ""
    response = f"Отзыв #{feedback.id} (год: {feedback.year})\n\n"
    response += f"Возраст: {feedback.age or 'не указан'}\n"
    response += f"Сфера: {feedback.job_field or 'не указана'}\n"
    response += f"Позиция: {feedback.position or 'не указана'}\n"
    response += f"Первый раз: {'Да' if feedback.first_time else 'Нет' if feedback.first_time is not None else 'не указано'}\n"
    response += f"Готов помочь: {'Да' if feedback.willing_to_help else 'Нет' if feedback.willing_to_help is not None else 'не указано'}\n\n"

    answers = feedback.answers or {}
    for answer_type in answer_order:
        answer = answers.get(answer_type)
        if answer:
            response += f"<i><b>{questions_map[answer_type]}</b></i>\n"
            response += f"{answer}\n\n"

    MAX_MESSAGE_LENGTH = 4000

    await send_long_message(message, response)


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


async def send_long_message(message: Message, text: str) -> None:
    """Отправляет длинное сообщение, разбивая на части если нужно.

    Args:
        message: Объект сообщения для ответа.
        text: Текст для отправки.
    """
    MAX_LENGTH = 4000

    has_html = "<" in text and ">" in text

    if len(text) <= MAX_LENGTH:
        await message.answer(text, parse_mode=ParseMode.HTML if has_html else None)
        return

    parts = []
    current = ""
    for line in text.split("\n"):
        if len(current) + len(line) + 1 > MAX_LENGTH:
            if current:
                parts.append(current)
                current = ""
        current += line + "\n"
    if current:
        parts.append(current)

    for part in parts:
        await message.answer(part, parse_mode=ParseMode.HTML if has_html else None)


TOPIC_WIDTH = 25
MAX_TOPICS_PER_MESSAGE = 50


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

    settings = get_app_settings()
    emojis = settings.emojis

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
        topic_link = f"/topic_{to_latin(topic_name).replace(' ', '_')}"

        if show_scale and include_sentiment:
            sentiment = topic.get("median_sentiment", 0)
            scale = render_scale(sentiment)
            lines.append(f"{scale} <b>{total}</b> {topic_name}")
        elif show_scale:
            total_sentiment = topic.get("total_median_sentiment", 0)
            scale = render_scale(total_sentiment)
            lines.append(
                f"{scale} <b>{total}</b> "
                f"({emojis.get('praises', '👏')} {topic['praises']}; "
                f"{emojis.get('problems', '😡')} {topic['problems']}; "
                f"{emojis.get('solutions', '💭')} {topic['solutions']}; "
                f"{emojis.get('proposals', '💡')} {topic['proposals']}; "
                f"{emojis.get('philosophy', '🤔')} {topic['philosophy']})"
            )
            lines.append(f"{topic_name} {topic_link}")
            lines.append("")
        elif show_breakdown and "praises" in topic:
            lines.append(f"<b>{total}</b> {topic_name}")
        else:
            lines.append(f"<b>{total}</b> {topic_name}")

    if remaining > 0:
        lines.append("")
        lines.append(f"<i>... и ещё {remaining} тем</i>")

    if show_scale:
        lines.append("")
        lines.append("Легенда: 🔴 негатив  ⚪ нейтрально  🟢 позитив")
        lines.append(
            f"         {emojis.get('praises', '👏')} похвала  {emojis.get('problems', '😡')} проблема  {emojis.get('proposals', '💡')} предложение  {emojis.get('solutions', '💭')} решение  {emojis.get('philosophy', '🤔')} философия"
        )

    return "\n".join(lines)


@router.message(Command("topics"))
async def cmd_topics(message: Message) -> None:
    """Обработчик команды /topics.

    Показывает список всех тем с разбивкой по типам.
    """
    async with get_session_maker()() as session:
        chunk_repo = ChunkRepository(session)
        topics = await chunk_repo.get_topics_summary()

    result = await format_topics_message(topics, show_scale=True, show_breakdown=True)
    await message.answer(f"Все темы:\n\n{result}", parse_mode=ParseMode.HTML)


@router.message(Command("topic_praises"))
async def cmd_topic_praises(message: Message) -> None:
    """Обработчик команды /topic_praises.

    Показывает темы только из похвалы.
    """
    async with get_session_maker()() as session:
        chunk_repo = ChunkRepository(session)
        topics = await chunk_repo.get_topics_by_chunk_type("praises")

    result = await format_topics_message(topics, include_sentiment=True)
    await message.answer(f"Темы в похвале:\n\n{result}", parse_mode=ParseMode.HTML)


@router.message(Command("topic_problems"))
async def cmd_topic_problems(message: Message) -> None:
    """Обработчик команды /topic_problems.

    Показывает темы только из проблем.
    """
    async with get_session_maker()() as session:
        chunk_repo = ChunkRepository(session)
        topics = await chunk_repo.get_topics_by_chunk_type("problems")

    result = await format_topics_message(topics, include_sentiment=True)
    await message.answer(f"Темы в проблемах:\n\n{result}", parse_mode=ParseMode.HTML)


@router.message(Command("topic_proposals"))
async def cmd_topic_proposals(message: Message) -> None:
    """Обработчик команды /topic_proposals.

    Показывает темы только из предложений.
    """
    async with get_session_maker()() as session:
        chunk_repo = ChunkRepository(session)
        topics = await chunk_repo.get_topics_by_chunk_type("proposals")

    result = await format_topics_message(topics, include_sentiment=True)
    await message.answer(f"Темы в предложениях:\n\n{result}", parse_mode=ParseMode.HTML)


@router.message(Command("topic_solutions"))
async def cmd_topic_solutions(message: Message) -> None:
    """Обработчик команды /topic_solutions.

    Показывает темы только из решений.
    """
    async with get_session_maker()() as session:
        chunk_repo = ChunkRepository(session)
        topics = await chunk_repo.get_topics_by_chunk_type("solutions")

    result = await format_topics_message(topics, include_sentiment=True)
    await message.answer(f"Темы в решениях:\n\n{result}", parse_mode=ParseMode.HTML)


@router.message(Command("topic_philosophy"))
async def cmd_topic_philosophy(message: Message) -> None:
    """Обработчик команды /topic_philosophy.

    Показывает темы только из философии.
    """
    async with get_session_maker()() as session:
        chunk_repo = ChunkRepository(session)
        topics = await chunk_repo.get_topics_by_chunk_type("philosophy")

    result = await format_topics_message(topics, include_sentiment=True)
    await message.answer(f"Темы в философии:\n\n{result}", parse_mode=ParseMode.HTML)


async def format_topic_details_message(
    topic_name: str,
    chunks: list[dict],
    chunk_type: str | None = None,
    total_count: int = 0,
    unique_feedbacks: int = 0,
) -> str:
    """Форматирует детали темы для вывода в боте.

    Args:
        topic_name: Название темы.
        chunks: Список чанков с данными.
        chunk_type: Тип чанка (если есть фильтр).
        total_count: Общее количество чанков.
        unique_feedbacks: Количество уникальных отзывов.

    Returns:
        Отформатированная строка для вывода.
    """
    if not chunks:
        return f"Тема «{topic_name}» не найдена."

    lines = []
    type_label = f" ({chunk_type})" if chunk_type else ""
    lines.append(f"Тема: <b>{topic_name}{type_label}</b>")

    if not chunk_type:
        type_counts = {"praises": 0, "problems": 0, "solutions": 0, "proposals": 0, "philosophy": 0}
        sentiments = []
        for chunk in chunks:
            ct = chunk.get("chunk_type", "")
            if ct in type_counts:
                type_counts[ct] += 1
            sentiments.append(chunk.get("sentiment", 0))
        settings = get_app_settings()
        emojis = settings.emojis

        from app.utils.colors import calculate_median

        median_sentiment = calculate_median(sentiments)
        scale = render_scale(median_sentiment)
        lines.append(f"{scale} {median_sentiment:.2f}")

        lines.append(
            f"Всего чанков: <b>{total_count}</b> "
            f"({emojis.get('praises', '👏')} {type_counts['praises']}; "
            f"{emojis.get('problems', '😡')} {type_counts['problems']}; "
            f"{emojis.get('solutions', '💭')} {type_counts['solutions']}; "
            f"{emojis.get('proposals', '💡')} {type_counts['proposals']}; "
            f"{emojis.get('philosophy', '🤔')} {type_counts['philosophy']})"
        )
    else:
        lines.append(f"Всего чанков: <b>{total_count}</b>")
        settings = get_app_settings()
        emojis = settings.emojis

    lines.append(f"Уникальных отзывов: <b>{unique_feedbacks}</b>")
    lines.append("")

    if chunk_type:
        settings = get_app_settings()
        emojis = settings.emojis

    for chunk in chunks:
        sentiment = chunk.get("sentiment", 0)
        scale = render_scale(sentiment)

        chunk_type_key = chunk.get("chunk_type", "")
        chunk_type_emoji = emojis.get(chunk_type_key, "")

        feedback_id = chunk.get("feedback_id", "")
        text = chunk.get("text", "")

        lines.append(f"{scale} {chunk_type_emoji} /feedback_{feedback_id}")
        lines.append(f"{text}")
        lines.append("")

    return "\n".join(lines)


@router.message(F.text.regexp(r"^/topic\s+(.+)$", flags=re.IGNORECASE))
async def cmd_topic(message: Message) -> None:
    """Обработчик команды /topic <название> [тип].

    Показывает детали конкретной темы.
    Формат: /topic <название> [тип]
    Примеры:
        /topic еда
        /topic еда похвала
        /topic организация проблема
    """
    match = re.match(r"^/topic\s+(.+)$", message.text, flags=re.IGNORECASE)
    if not match:
        return

    args = match.group(1).strip().split()
    topic_name = args[0]
    chunk_type = args[1] if len(args) > 1 else None

    chunk_type_map = {
        "похвала": "praises",
        "praises": "praises",
        "проблема": "problems",
        "проблемы": "problems",
        "problems": "problems",
        "предложение": "proposals",
        "предложения": "proposals",
        "proposals": "proposals",
        "решение": "solutions",
        "решения": "solutions",
        "solutions": "solutions",
        "философия": "philosophy",
        "philosophy": "philosophy",
    }

    if chunk_type and chunk_type in chunk_type_map:
        chunk_type = chunk_type_map[chunk_type]

    async with get_session_maker()() as session:
        chunk_repo = ChunkRepository(session)
        topic_data = await chunk_repo.get_topic_details(
            topic_name=topic_name,
            chunk_type=chunk_type,
            limit=10000,
            offset=0,
        )

    if not topic_data or not topic_data.get("chunks"):
        await message.answer(f"Тема «{topic_name}» не найдена.")
        return

    result = await format_topic_details_message(
        topic_name=topic_name,
        chunks=topic_data["chunks"],
        chunk_type=chunk_type,
        total_count=topic_data["total_chunks"],
        unique_feedbacks=topic_data["unique_feedbacks"],
    )
    await send_long_message(message, result)


@router.message(F.text.regexp(r"^/topic_(\S+)(?:\s+(\w+))?$", flags=re.IGNORECASE))
async def cmd_topic_underscore(message: Message) -> None:
    """Обработчик команды /topic_<название> [тип].

    Показывает детали конкретной темы.
    Формат: /topic_<название> [тип]
    Примеры:
        /topic_еда
        /topic_еда_организация
        /topic_еда похвала
    """
    match = re.match(r"^/topic_(\S+)(?:\s+(\w+))?$", message.text, flags=re.IGNORECASE)
    if not match:
        return

    topic_name_input = match.group(1)
    topic_name_input = (
        topic_name_input.replace("_", "\x00").replace("\x00\x00", "-").replace("\x00", " ")
    )
    topic_name = to_cyrillic(topic_name_input)
    chunk_type = match.group(2)

    chunk_type_map = {
        "похвала": "praises",
        "praises": "praises",
        "проблема": "problems",
        "проблемы": "problems",
        "problems": "problems",
        "предложение": "proposals",
        "предложения": "proposals",
        "proposals": "proposals",
        "решение": "solutions",
        "решения": "solutions",
        "solutions": "solutions",
        "философия": "philosophy",
        "philosophy": "philosophy",
    }

    if chunk_type and chunk_type in chunk_type_map:
        chunk_type = chunk_type_map[chunk_type]

    async with get_session_maker()() as session:
        chunk_repo = ChunkRepository(session)
        topic_data = await chunk_repo.get_topic_details(
            topic_name=topic_name,
            chunk_type=chunk_type,
            limit=10000,
            offset=0,
        )

    if not topic_data or not topic_data.get("chunks"):
        await message.answer(f"Тема «{topic_name}» не найдена.")
        return

    result = await format_topic_details_message(
        topic_name=topic_name,
        chunks=topic_data["chunks"],
        chunk_type=chunk_type,
        total_count=topic_data["total_chunks"],
        unique_feedbacks=topic_data["unique_feedbacks"],
    )
    await send_long_message(message, result)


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
