import csv
import io
from datetime import datetime
from pathlib import Path

from celery import chain, group

from app.core.config import get_app_settings
from app.core.logging import get_logger
from app.db.database import async_session_maker
from app.db.models import RawFeedback
from app.db.repositories import RawFeedbackRepository, ChunkRepository
from app.llm.base import LLMProvider
from app.llm.deepseek import get_llm_provider
from app.services.chunking import ChunkingService, EmbeddingService
from app.workers.celery import celery_app

logger = get_logger(__name__)


def get_csv_questions_mapping() -> dict:
    return {
        "Что такое «Бессонница» для вас?": "philosophy",
        "Что на «Бессоннице—2025» было сделано особенно круто? Кому хотелось бы сказать спасибо?": "praise",
        "Что на «Бессоннице—2025» вам категорически не понравилось? Что хотелось бы улучшить?": "problems",
        "Есть ли у вас новые идеи для фестиваля на следующий год?": "ideas",
    }


@celery_app.task(bind=True, max_retries=3)
def process_csv_upload(self, file_content: str, year: int, delimiter: str = ","):
    app_settings = get_app_settings()
    csv_config = app_settings.csv
    batch_size = csv_config.get("batch_size", 20)
    
    reader = csv.DictReader(io.StringIO(file_content), delimiter=delimiter)
    
    rows = list(reader)
    feedback_ids = []
    
    async def _process():
        async with async_session_maker() as session:
            feedback_repo = RawFeedbackRepository(session)
            
            for row in rows:
                answers = dict(row)
                
                age = answers.get("Сколько вам лет?")
                job_field = answers.get("В какой сфере вы работаете?")
                position = answers.get("Какая у вас позиция?")
                
                feedback = await feedback_repo.create(
                    year=year,
                    age=age,
                    job_field=job_field,
                    position=position,
                    answers=answers,
                )
                feedback_ids.append(feedback.id)
                
                process_feedback_chunking.delay(feedback.id)
    
    import asyncio
    asyncio.run(_process())
    
    return {"feedback_count": len(feedback_ids), "feedback_ids": feedback_ids}


@celery_app.task(bind=True, max_retries=3)
def process_feedback_chunking(self, feedback_id: int):
    app_settings = get_app_settings()
    processing_config = app_settings.processing
    chunk_batch_size = processing_config.get("chunk_batch_size", 20)
    
    logger.info("processing_feedback", feedback_id=feedback_id)
    
    async def _process():
        async with async_session_maker() as session:
            feedback_repo = RawFeedbackRepository(session)
            chunk_repo = ChunkRepository(session)
            
            feedback = await feedback_repo.get_by_id(feedback_id)
            if not feedback:
                logger.error("feedback_not_found", feedback_id=feedback_id)
                return
            
            answers = feedback.answers
            chunking_service = ChunkingService()
            embedding_service = EmbeddingService()
            
            questions_map = get_csv_questions_mapping()
            chunks_to_create = []
            
            for question, question_type in questions_map.items():
                answer = answers.get(question, "")
                
                if question_type == "philosophy":
                    chunks = await chunking_service.chunk_philosophy(answer)
                else:
                    chunks = await chunking_service.chunk_answer(answer, question)
                
                if not chunks:
                    continue
                
                chunk_texts = [chunk.text for chunk in chunks]
                embeddings = await embedding_service.embed_texts(chunk_texts)
                
                for chunk, embedding in zip(chunks, embeddings):
                    chunks_to_create.append({
                        "raw_feedback_id": feedback_id,
                        "text": chunk.text,
                        "embedding": embedding,
                        "sentiment": chunk.sentiment,
                        "topics": chunk.topics,
                        "chunk_type": chunk.chunk_type,
                        "chunk_metadata": {
                            "age": feedback.age,
                            "job_field": feedback.job_field,
                            "year": feedback.year,
                            "original_question": question,
                        },
                    })
            
            if chunks_to_create:
                await chunk_repo.create_batch(chunks_to_create)
                await session.commit()
                
            logger.info(
                "feedback_processed",
                feedback_id=feedback_id,
                chunks_created=len(chunks_to_create)
            )
            
            return {"chunks_created": len(chunks_to_create)}
    
    import asyncio
    return asyncio.run(_process())


@celery_app.task(bind=True, max_retries=3)
def generate_embeddings_batch(self, chunk_ids: list[int]):
    logger.info("generating_embeddings_batch", chunk_count=len(chunk_ids))
    
    async def _process():
        async with async_session_maker() as session:
            chunk_repo = ChunkRepository(session)
            embedding_service = EmbeddingService()
            
            updated_count = 0
            
            for chunk_id in chunk_ids:
                chunk = await chunk_repo.get_by_id(chunk_id)
                if chunk and not chunk.embedding:
                    embedding = await embedding_service.embed_text(chunk.text)
                    
                    chunk.embedding = embedding
                    await session.flush()
                    updated_count += 1
            
            await session.commit()
            
            logger.info(
                "embeddings_generated",
                updated_count=updated_count
            )
            
            return {"updated_count": updated_count}
    
    import asyncio
    return asyncio.run(_process())


def get_current_year() -> int:
    now = datetime.now()
    if now.month <= 6:
        return now.year - 1
    return now.year
