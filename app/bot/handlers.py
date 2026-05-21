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
from prometheus_client import Counter

from app.bot.client import BotAPIError, get_client
from app.bot.templates import get_bot_messages, render_bot_template
from app.core.config import get_app_settings, get_settings
from app.core.logging import get_logger

bot_commands = Counter("bot_commands_total", "Total bot commands", ["command"])


def escape_html(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


logger = get_logger(__name__)

router = Router()

settings = get_settings()
app_settings = get_app_settings()

_bot_messages = get_bot_messages()
FEEDBACK_NOT_FOUND = _bot_messages["errors"]["feedback_not_found"]


def _map_chunk_type(user_input: str) -> str | None:
    chunk_type_names = get_app_settings().chunk_type_names
    if user_input in chunk_type_names:
        return user_input
    for type_id, name in chunk_type_names.items():
        if name.lower() == user_input.lower():
            return type_id
    return None


HELP_TEXT = render_bot_template(
    "help.txt",
    commands=_bot_messages["commands"],
)


@router.message(Command("start"))
async def cmd_start(message: Message) -> None:
    bot_commands.labels(command="start").inc()
    await message.answer(
        "Привет! Я бот для анализа отзывов с фестиваля «Бессонница».\n\n" + HELP_TEXT
    )


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    bot_commands.labels(command="help").inc()
    await message.answer(HELP_TEXT)


@router.message(F.text.regexp(r"^/feedback_(\d+)$"))
async def cmd_feedback_underscore(message: Message) -> None:
    match = re.match(r"^/feedback_(\d+)$", message.text)
    if not match:
        return
    bot_commands.labels(command="feedback").inc()
    await _handle_feedback(message, int(match.group(1)))


@router.message(Command("feedback"))
async def cmd_feedback_space(message: Message) -> None:
    text = message.text or ""
    parts = text.split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip().isdigit():
        await message.answer("Формат: /feedback <ID>")
        return
    bot_commands.labels(command="feedback").inc()
    await _handle_feedback(message, int(parts[1].strip()))


async def _handle_feedback(message: Message, feedback_id: int) -> None:
    client = get_client()

    try:
        data = await client.get_feedback(feedback_id)
    except BotAPIError as e:
        if e.status_code == 404:
            await message.answer(FEEDBACK_NOT_FOUND)
        else:
            await message.answer("Ошибка при получении отзыва. Попробуйте позже.")
        return

    questions_map = get_app_settings().csv.get("questions", {})
    answer_order = ["personal", "praise", "problem", "solution", "proposal"]

    response = f"Отзыв #{data['id']} (год: {data.get('year', 'не указан')})\n\n"
    response += f"Возраст: {data.get('age') or 'не указан'}\n"
    response += f"Сфера: {data.get('occupation') or 'не указана'}\n"
    response += f"Позиция: {data.get('position') or 'не указана'}\n"
    first_time = data.get("first_time")
    response += f"Первый раз: {'Да' if first_time else 'Нет' if first_time is not None else 'не указано'}\n"
    willing = data.get("willing_to_help")
    response += f"Готов помочь: {'Да' if willing else 'Нет' if willing is not None else 'не указано'}\n\n"

    answers = data.get("answers", [])
    for ans in answers:
        qtype = ans.get("question_type", "")
        if qtype not in answer_order:
            continue
        answer_text = ans.get("answer_text", "")
        if answer_text:
            response += f"<i><b>{questions_map.get(qtype, qtype)}</b></i>\n"
            response += f"{escape_html(answer_text)}\n\n"

    await send_long_message(message, response)


def render_scale(sentiment: float) -> str:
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
                f"{emojis.get('personal', '💖')} {topic['personal']})"
            )
            lines.append(f"{escape_html(topic_name)} {topic_link}")
            lines.append("")

    if remaining > 0:
        lines.append("")
        lines.append(f"<i>... и ещё {remaining} тем</i>")

    lines.append("")
    lines.append("Легенда: 🔴 негатив  ⚪ нейтрально  🟢 позитив")
    lines.append(
        f"         {emojis.get('praise', '👏')} похвала  {emojis.get('problem', '😡')} проблема  {emojis.get('proposal', '💡')} предложение  {emojis.get('solution', '💭')} решение  {emojis.get('personal', '💖')} личное"
    )

    return "\n".join(lines)


@router.message(Command("topics"))
async def cmd_topics(message: Message) -> None:
    bot_commands.labels(command="topics").inc()
    client = get_client()
    try:
        topics = await client.get_topics_summary()
    except BotAPIError:
        await message.answer("Ошибка при получении тем. Попробуйте позже.")
        return

    result = await format_topics_message(topics)
    await message.answer(f"Все темы:\n\n{result}", parse_mode=ParseMode.HTML)


@router.message(Command("topics_praise"))
async def cmd_topic_praises(message: Message) -> None:
    bot_commands.labels(command="topics_praise").inc()
    client = get_client()
    try:
        topics = await client.get_topics_summary(type=["praise"])
    except BotAPIError:
        await message.answer("Ошибка при получении тем. Попробуйте позже.")
        return

    result = await format_topics_message(topics, include_sentiment=True)
    await message.answer(f"Темы в похвале:\n\n{result}", parse_mode=ParseMode.HTML)


@router.message(Command("topics_problem"))
async def cmd_topic_problems(message: Message) -> None:
    bot_commands.labels(command="topics_problem").inc()
    client = get_client()
    try:
        topics = await client.get_topics_summary(type=["problem"])
    except BotAPIError:
        await message.answer("Ошибка при получении тем. Попробуйте позже.")
        return

    result = await format_topics_message(topics, include_sentiment=True)
    await message.answer(f"Темы в проблемах:\n\n{result}", parse_mode=ParseMode.HTML)


@router.message(Command("topics_proposal"))
async def cmd_topic_proposals(message: Message) -> None:
    bot_commands.labels(command="topics_proposal").inc()
    client = get_client()
    try:
        topics = await client.get_topics_summary(type=["proposal"])
    except BotAPIError:
        await message.answer("Ошибка при получении тем. Попробуйте позже.")
        return

    result = await format_topics_message(topics, include_sentiment=True)
    await message.answer(f"Темы в предложениях:\n\n{result}", parse_mode=ParseMode.HTML)


@router.message(Command("topics_solution"))
async def cmd_topic_solutions(message: Message) -> None:
    bot_commands.labels(command="topics_solution").inc()
    client = get_client()
    try:
        topics = await client.get_topics_summary(type=["solution"])
    except BotAPIError:
        await message.answer("Ошибка при получении тем. Попробуйте позже.")
        return

    result = await format_topics_message(topics, include_sentiment=True)
    await message.answer(f"Темы в решениях:\n\n{result}", parse_mode=ParseMode.HTML)


@router.message(Command("topics_personal"))
async def cmd_topics_personal(message: Message) -> None:
    bot_commands.labels(command="topics_personal").inc()
    client = get_client()
    try:
        topics = await client.get_topics_summary(type=["personal"])
    except BotAPIError:
        await message.answer("Ошибка при получении тем. Попробуйте позже.")
        return

    result = await format_topics_message(topics, include_sentiment=True)
    await message.answer(f"Темы: личное\n\n{result}", parse_mode=ParseMode.HTML)


async def format_topic_details_message(
    topic_name: str,
    chunks: list[dict],
    chunk_type: str | None = None,
    total_count: int = 0,
    unique_feedbacks: int = 0,
) -> str:
    if not chunks:
        return f"Тема «{topic_name}» не найдена."

    lines = []
    type_label = f" ({chunk_type})" if chunk_type else ""
    lines.append(f"Тема: <b>{escape_html(topic_name)}{type_label}</b>")

    if not chunk_type:
        type_counts = {"praise": 0, "problem": 0, "solution": 0, "proposal": 0, "personal": 0}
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
            f"{emojis.get('personal', '💖')} {type_counts['personal']})"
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

    prev_feedback_id = None
    for chunk in chunks:
        sentiment = chunk.get("sentiment", 0)
        scale = render_scale(sentiment)

        chunk_type_key = chunk.get("chunk_type", "")
        chunk_type_emoji = emojis.get(chunk_type_key, "")

        feedback_id = chunk.get("feedback_id", "")
        text = chunk.get("text", "")

        new_group = feedback_id != prev_feedback_id

        if prev_feedback_id is not None and new_group:
            lines.append("")

        if new_group:
            lines.append(f"{scale} {chunk_type_emoji} /feedback_{feedback_id}")
        else:
            lines.append(f"{scale} {chunk_type_emoji}")

        lines.append(f"{escape_html(text)}")
        prev_feedback_id = feedback_id

    return "\n".join(lines)


@router.message(F.text.regexp(r"^/topic\s+(.+)$", flags=re.IGNORECASE))
async def cmd_topic(message: Message) -> None:
    bot_commands.labels(command="topic").inc()
    match = re.match(r"^/topic\s+(.+)$", message.text, flags=re.IGNORECASE)
    if not match:
        return

    args = match.group(1).strip().split()
    topic_name = args[0]
    chunk_type = args[1] if len(args) > 1 else None

    if chunk_type:
        chunk_type = _map_chunk_type(chunk_type)

    client = get_client()
    try:
        topic_data = await client.get_chunks_by_topic(
            topic_name=topic_name,
            chunk_type=chunk_type,
            limit=10000,
            sort_order="desc",
        )
    except BotAPIError:
        await message.answer("Ошибка при получении данных темы. Попробуйте позже.")
        return

    if not topic_data.get("chunks"):
        await message.answer(f"Тема «{topic_name}» не найдена.")
        return

    result = await format_topic_details_message(
        topic_name=topic_name,
        chunks=topic_data["chunks"],
        chunk_type=chunk_type,
        total_count=topic_data["total_count"],
        unique_feedbacks=topic_data["unique_feedbacks"],
    )
    await send_long_message(message, result)


@router.message(Command("search"))
async def cmd_search(message: Message) -> None:
    bot_commands.labels(command="search").inc()
    text = message.text or ""
    parts = text.split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        await message.answer("Формат: /search <запрос>\nНапример: /search дороги")
        return

    query = parts[1].strip()
    client = get_client()

    try:
        data = await client.search(query, limit=10)
    except BotAPIError:
        await message.answer("Ошибка при поиске. Попробуйте позже.")
        return

    items = data.get("items", [])
    total_count = data.get("total_count", 0)

    if not items:
        await message.answer(f"По запросу «{query}» ничего не найдено.")
        return

    lines = [f"Результаты поиска по «{escape_html(query)}»: <b>{total_count}</b>", ""]
    for item in items[:10]:
        sentiment = item.get("sentiment", 0)
        scale = render_scale(sentiment)
        chunk_type = item.get("chunk_type", "")
        emoji = get_app_settings().emojis.get(chunk_type, "")
        feedback_id = item.get("feedback_id", "")
        text = item.get("text", "")
        lines.append(f"{scale} {emoji} /feedback_{feedback_id}")
        lines.append(f"{escape_html(text[:200])}{'...' if len(text) > 200 else ''}")
        lines.append("")

    await send_long_message(message, "\n".join(lines))


def get_bot() -> Bot:
    return Bot(token=settings.telegram_bot_token)


def get_router() -> Router:
    return router
