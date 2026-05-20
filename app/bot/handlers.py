"""
Обработчики команд Telegram бота.

Содержит все обработчики для команд бота (/help, /topics, /feedback_<id>, /search).

Variables:
    HELP_TEXT: Текст справки для пользователей.
    FEEDBACK_NOT_FOUND: Сообщение об отсутствии отзыва.
"""

import re

from aiogram import Bot, F, Router
from aiogram.enums import ParseMode
from aiogram.filters import Command
from aiogram.types import Message

from app.bot.templates import get_bot_messages, render_bot_template
from app.core.config import get_app_settings, get_settings
from app.core.logging import get_logger
from app.db.database import get_session_maker
from app.db.repositories import AnalyticsRepository


def escape_html(text: str) -> str:
    """Экранирует спецсимволы для Telegram HTML parse mode.

    Args:
        text: Исходный текст.

    Returns:
        Текст с экранированными символами <, >, &.
    """
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


logger = get_logger(__name__)

# Создаем роутер
router = Router()

# Инициализируем настройки
settings = get_settings()
app_settings = get_app_settings()

# Загружаем сообщения из конфига
_bot_messages = get_bot_messages()
FEEDBACK_NOT_FOUND = _bot_messages["errors"]["feedback_not_found"]

# Обратный маппинг для определения ключа типа по русскому названию
# Ключи в settings.chunk_type_names — это type_id, значения — русские названия
def _map_chunk_type(user_input: str) -> str | None:
    """Преобразует ввод пользователя в ключ типа чанка через настройки."""
    chunk_type_names = get_app_settings().chunk_type_names
    # Прямое совпадение с ключом
    if user_input in chunk_type_names:
        return user_input
    # Обратный поиск по русскому названию
    for type_id, name in chunk_type_names.items():
        if name.lower() == user_input.lower():
            return type_id
    return None

# Формируем HELP_TEXT из шаблона
HELP_TEXT = render_bot_template(
    "help.txt",
    commands=_bot_messages["commands"],
)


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
        from app.db.repositories import FeedbackAnswerRepository, FeedbackRepository

        feedback_repo = FeedbackRepository(session)
        feedback_answer_repo = FeedbackAnswerRepository(session)

        feedback = await feedback_repo.get_by_id(feedback_id)

        if not feedback:
            await message.answer(FEEDBACK_NOT_FOUND)
            return

        feedback_answers = await feedback_answer_repo.get_by_feedback_id(feedback_id)
        answers = {fa.question_type: fa.answer_text for fa in feedback_answers}

    # Маппинг типов вопросов к тексту вопроса (из настроек)
    questions_map = get_app_settings().csv.get("questions", {})

    answer_order = ["vibe", "praise", "problem", "solution", "proposal"]

    response = ""
    response = f"Отзыв #{feedback.id} (год: {feedback.year})\n\n"
    response += f"Возраст: {feedback.age or 'не указан'}\n"
    response += f"Сфера: {feedback.occupation or 'не указана'}\n"
    response += f"Позиция: {feedback.position or 'не указана'}\n"
    response += f"Первый раз: {'Да' if feedback.first_time else 'Нет' if feedback.first_time is not None else 'не указано'}\n"
    response += f"Готов помочь: {'Да' if feedback.willing_to_help else 'Нет' if feedback.willing_to_help is not None else 'не указано'}\n\n"
    for answer_type in answer_order:
        answer = answers.get(answer_type)
        if answer:
            response += f"<i><b>{questions_map[answer_type]}</b></i>\n"
            response += f"{escape_html(answer)}\n\n"

    await send_long_message(message, response)


def render_scale(sentiment: float) -> str:
    """Рендерит шкалу сентимента из 7 символов.

    Args:
        sentiment: Значение сентимента от -1 до 1.

    Returns:
        Строка из 7 символов: emoji + 6 dashes, позиция emoji зависит от сентимента.
    """
    settings = get_app_settings()
    scale_positions = settings.telegram.get("scale_positions", 6)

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
        text: Текст для отправки (уже должен быть корректно экранирован).
    """
    settings = get_app_settings()
    max_length = settings.telegram.get("max_message_length", 4000)

    has_html = bool(re.search(r"<[a-zA-Z/]", text))

    if len(text) <= max_length:
        await message.answer(text, parse_mode=ParseMode.HTML if has_html else None)
        return

    parts = []
    current = ""
    for line in text.split("\n"):
        if len(current) + len(line) + 1 > max_length:
            if current:
                parts.append(current)
                current = ""
        current += line + "\n"
    if current:
        parts.append(current)

    for part in parts:
        await message.answer(part, parse_mode=ParseMode.HTML if has_html else None)


async def format_topics_message(
    topics: list[dict],
    include_sentiment: bool = False,
    limit: int | None = None,
) -> str:
    """Форматирует список тем для вывода в боте.

    Args:
        topics: Список словарей с данными тем.
        include_sentiment: Включать ли сентимент (иначе — шкала + разбивка).
        limit: Максимальное количество тем для отображения (по умолчанию из конфига).

    Returns:
        Отформатированная строка со списком тем.
    """
    settings = get_app_settings()
    if limit is None:
        limit = settings.telegram.get("max_topics_per_message", 50)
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

        if include_sentiment:
            sentiment = topic.get("median_sentiment", 0)
            scale = render_scale(sentiment)
            lines.append(f"{scale} <b>{total}</b> {escape_html(topic_name)}")
        else:
            total_sentiment = topic.get("total_median_sentiment", 0)
            scale = render_scale(total_sentiment)
            topic_link = f"/topic {escape_html(topic_name)}"
            lines.append(
                f"{scale} <b>{total}</b> "
                f"({emojis.get('praise', '👏')} {topic['praise']}; "
                f"{emojis.get('problem', '😡')} {topic['problem']}; "
                f"{emojis.get('solution', '💭')} {topic['solution']}; "
                f"{emojis.get('proposal', '💡')} {topic['proposal']}; "
                f"{emojis.get('vibe', '✨')} {topic['vibe']})"
            )
            lines.append(f"{escape_html(topic_name)} {topic_link}")
            lines.append("")

    if remaining > 0:
        lines.append("")
        lines.append(f"<i>... и ещё {remaining} тем</i>")

    lines.append("")
    lines.append("Легенда: 🔴 негатив  ⚪ нейтрально  🟢 позитив")
    lines.append(
        f"         {emojis.get('praise', '👏')} похвала  {emojis.get('problem', '😡')} проблема  {emojis.get('proposal', '💡')} предложение  {emojis.get('solution', '💭')} решение  {emojis.get('vibe', '✨')} вайб"
    )

    return "\n".join(lines)


@router.message(Command("topics"))
async def cmd_topics(message: Message) -> None:
    """Обработчик команды /topics.

    Показывает список всех тем с разбивкой по типам.
    """
    async with get_session_maker()() as session:
        analytics_repo = AnalyticsRepository(session)
        topics, _ = await analytics_repo.get_topics_summary()

    result = await format_topics_message(topics)
    await message.answer(f"Все темы:\n\n{result}", parse_mode=ParseMode.HTML)


@router.message(Command("topics_praise"))
async def cmd_topic_praises(message: Message) -> None:
    """Обработчик команды /topic_praises.

    Показывает темы только из похвалы.
    """
    async with get_session_maker()() as session:
        analytics_repo = AnalyticsRepository(session)
        topics, _ = await analytics_repo.get_topics_by_chunk_type("praise")

    result = await format_topics_message(topics, include_sentiment=True)
    await message.answer(f"Темы в похвале:\n\n{result}", parse_mode=ParseMode.HTML)


@router.message(Command("topics_problem"))
async def cmd_topic_problems(message: Message) -> None:
    """Обработчик команды /topic_problems.

    Показывает темы только из проблем.
    """
    async with get_session_maker()() as session:
        analytics_repo = AnalyticsRepository(session)
        topics, _ = await analytics_repo.get_topics_by_chunk_type("problem")

    result = await format_topics_message(topics, include_sentiment=True)
    await message.answer(f"Темы в проблемах:\n\n{result}", parse_mode=ParseMode.HTML)


@router.message(Command("topics_proposal"))
async def cmd_topic_proposals(message: Message) -> None:
    """Обработчик команды /topic_proposals.

    Показывает темы только из предложений.
    """
    async with get_session_maker()() as session:
        analytics_repo = AnalyticsRepository(session)
        topics, _ = await analytics_repo.get_topics_by_chunk_type("proposal")

    result = await format_topics_message(topics, include_sentiment=True)
    await message.answer(f"Темы в предложениях:\n\n{result}", parse_mode=ParseMode.HTML)


@router.message(Command("topics_solution"))
async def cmd_topic_solutions(message: Message) -> None:
    """Обработчик команды /topic_solutions.

    Показывает темы только из решений.
    """
    async with get_session_maker()() as session:
        analytics_repo = AnalyticsRepository(session)
        topics, _ = await analytics_repo.get_topics_by_chunk_type("solution")

    result = await format_topics_message(topics, include_sentiment=True)
    await message.answer(f"Темы в решениях:\n\n{result}", parse_mode=ParseMode.HTML)


@router.message(Command("topics_vibe"))
async def cmd_topic_vibes(message: Message) -> None:
    """Обработчик команды /topic_vibes.

    Показывает темы только из вайбов.
    """
    async with get_session_maker()() as session:
        analytics_repo = AnalyticsRepository(session)
        topics, _ = await analytics_repo.get_topics_by_chunk_type("vibe")

    result = await format_topics_message(topics, include_sentiment=True)
    await message.answer(f"Темы в вайбах:\n\n{result}", parse_mode=ParseMode.HTML)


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
    lines.append(f"Тема: <b>{escape_html(topic_name)}{type_label}</b>")

    if not chunk_type:
        type_counts = {"praise": 0, "problem": 0, "solution": 0, "proposal": 0, "vibe": 0}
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
            f"({emojis.get('praise', '👏')} {type_counts['praise']}; "
            f"{emojis.get('problem', '😡')} {type_counts['problem']}; "
            f"{emojis.get('solution', '💭')} {type_counts['solution']}; "
            f"{emojis.get('proposal', '💡')} {type_counts['proposal']}; "
            f"{emojis.get('vibe', '✨')} {type_counts['vibe']})"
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
        lines.append(f"{escape_html(text)}")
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

    if chunk_type:
        chunk_type = _map_chunk_type(chunk_type)

    async with get_session_maker()() as session:
        analytics_repo = AnalyticsRepository(session)
        topic_data = await analytics_repo.get_topic_details(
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
