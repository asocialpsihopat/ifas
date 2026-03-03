import re
from typing import Optional

from aiogram import Router, F, Bot
from aiogram.filters import Command
from aiogram.types import Message, FSInputFile
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.redis import RedisStorage

from app.core.config import get_settings, get_app_settings
from app.core.logging import get_logger
from app.db.database import async_session_maker
from app.db.repositories import RawFeedbackRepository
from app.services.rag import RagService
from app.bot.context import ConversationContext

logger = get_logger(__name__)

router = Router()

settings = get_settings()
app_settings = get_app_settings()

rag_service = RagService()
conversation_context = ConversationContext(settings.redis_url)

HELP_TEXT = """
Я — бот для анализа отзывов с фестиваля «Бессонница».

Команды:
/help — показать эту справку
/sources — показать источники последнего ответа
/feedback_<id> — показать полный отзыв по ID

Вы можете задавать вопросы в свободной форме, например:
— «Что больше всего понравилось гостям?»
— «Какие проблемы с дорогами?»
— «Что говорят о еде?»
"""

FEEDBACK_NOT_FOUND = "Отзыв с таким ID не найден."
NO_SOURCES = "Я ещё не отвечал на ваши вопросы."


class FeedbackStates(StatesGroup):
    waiting_for_question = State()


@router.message(Command("start"))
async def cmd_start(message: Message):
    await message.answer(
        "Привет! Я бот для анализа отзывов с фестиваля «Бессонница».\n\n"
        + HELP_TEXT
    )


@router.message(Command("help"))
async def cmd_help(message: Message):
    await message.answer(HELP_TEXT)


@router.message(Command("sources"))
async def cmd_sources(message: Message):
    user_id = message.from_user.id
    
    sources = await conversation_context.get_last_sources(user_id)
    
    if not sources:
        await message.answer(NO_SOURCES)
        return
    
    feedback_ids = set()
    
    async with async_session_maker() as session:
        from app.db.repositories import ChunkRepository
        chunk_repo = ChunkRepository(session)
        
        for chunk_id in sources:
            chunk = await chunk_repo.get_by_id(chunk_id)
            if chunk:
                feedback_ids.add(chunk.raw_feedback_id)
    
    if not feedback_ids:
        await message.answer("Не удалось найти связанные отзывы.")
        return
    
    response = "Источники последнего ответа:\n\n"
    for fb_id in sorted(feedback_ids):
        response += f"• /feedback_{fb_id}\n"
    
    await message.answer(response)


@router.message(F.text.regexp(r"^/feedback_(\d+)$"))
async def cmd_feedback(message: Message):
    match = re.match(r"^/feedback_(\d+)$", message.text)
    if not match:
        return
    
    feedback_id = int(match.group(1))
    
    async with async_session_maker() as session:
        feedback_repo = RawFeedbackRepository(session)
        feedback = await feedback_repo.get_by_id(feedback_id)
    
    if not feedback:
        await message.answer(FEEDBACK_NOT_FOUND)
        return
    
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


@router.message()
async def handle_question(message: Message, state: FSMContext):
    if message.text and message.text.startswith("/"):
        return
    
    user_id = message.from_user.id
    question = message.text
    
    logger.info("user_question", user_id=user_id, question=question)
    
    history = await conversation_context.get_history(user_id)
    
    try:
        answer, chunk_ids = await rag_service.answer_question(
            question=question,
            conversation_history=history,
        )
        
        await conversation_context.add_message(user_id, question, answer)
        await conversation_context.set_last_sources(user_id, chunk_ids)
        
        await message.answer(answer)
        
        logger.info(
            "answer_sent",
            user_id=user_id,
            chunk_count=len(chunk_ids)
        )
        
    except Exception as e:
        logger.error("answer_error", user_id=user_id, error=str(e))
        await message.answer(
            "Произошла ошибка при обработке вашего вопроса. Попробуйте позже."
        )


def get_bot() -> Bot:
    return Bot(token=settings.telegram_bot_token)


def get_router() -> Router:
    return router
