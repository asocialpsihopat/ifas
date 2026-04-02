###############################################################################
# Архитектура системы
###############################################################################

Обзор архитектуры системы анализа отзывов Insomnia (IFAS).

Модель C4
=========

C4 модель - это иерархическая система для визуализации архитектуры программного
обеспечения на четырех уровнях: Контекст, Контейнер, Компонент, Код.

Уровень 1: Контекст (Context)
------------------------------

.. mermaid::

    graph TD
        Guest[Гость фестиваля] -->|заполняет| Form[Форма обратной связи]
        Form -->|CSV| System[IFAS]
        Organizer[Организатор] -->|вопросы| Telegram[ Telegram бот]
        Organizer -->|управление| Admin[Веб-админка]
        System -->|запросы| LLM[LLM Provider<br/>(DeepSeek)]
        
        style System fill:#f9f,stroke:#333,stroke-width:2px
        style LLM fill:#ff9,stroke:#333,stroke-width:2px

**Описание:**
- **Гость** заполняет форму обратной связи на фестивале
- Данные экспортируются в CSV и загружаются в систему
- **Организаторы** задают вопросы через Telegram бот
- **Организаторы** управляют данными через веб-админку
- Система использует LLM для анализа отзывов

Уровень 2: Контейнер (Container)
-------------------------------

.. mermaid::

    graph TB
        subgraph "Insomnia Feedback Analysis System"
            Bot[Telegram бот<br/>aiogram] -->|async| Rag[RAG сервис]
            Admin[Веб-админка<br/>FastAPI] -->|async| Workers[Celery workers]
            Rag -->|async| DB[(PostgreSQL<br/>+pgvector)]
            Workers -->|async| DB
            Rag -->|async| LLM[LLM API]
            Workers -->|async| LLM
            Redis[(Redis)] -->|sessions| Bot
            Redis -->|broker| Workers
        end
        
        style Bot fill:#9f9,stroke:#333
        style Admin fill:#9f9,stroke:#333
        style Workers fill:#9f9,stroke:#333
        style DB fill:#ff9,stroke:#333
        style Redis fill:#ff9,stroke:#333

**Компоненты:**

1. **Telegram бот (aiogram)**
   - Обрабатывает команды /help, /sources, /feedback_<id>
   - Использует RAG для ответов на вопросы
   - Хранит контекст разговора в Redis

2. **Веб-админка (FastAPI)**
   - HTTP Basic Auth для администраторов
   - Загрузка CSV файлов
   - Просмотр и удаление отзывов
   - Управление темами и вопросами

3. **Celery workers**
   - Обработка CSV загрузок
   - Разбиение отзывов на чанки (многоэтапное)
   - Генерация эмбеддингов

4. **PostgreSQL + pgvector**
   - Хранение отзывов и чанков
   - Векторный поиск (HNSW индекс)

Уровень 3: Компонент (Component)
--------------------------------

.. mermaid::

    graph LR
        subgraph "RAG Service"
            Q[Вопрос пользователя] -->|embed| E[Embedding сервис]
            E -->|vector search| Repo[ChunkRepository]
            Repo -->|chunks| C[Контекст]
            C -->|prompt| LLM[LLM Provider]
            LLM -->|ответ| A[Ответ]
        end
        
        style E fill:#9ff,stroke:#333
        style Repo fill:#9ff,stroke:#333
        style C fill:#9ff,stroke:#333

**Описание RAG:**

1. Вопрос пользователя преобразуется в вектор (эмбеддинг)
2. Векторный поиск в PostgreSQL находит похожие чанки
3. Формируется контекст из найденных чанков
4. LLM генерирует ответ на основе контекста

Модели данных
=============

.. mermaid::

    erDiagram
        SourceFeedback ||--|| Feedback : "1:1"
        Feedback ||--o{ FeedbackAnswer : has
        Feedback ||--o{ Chunk : produces
        Feedback ||--o{ ChunkRelation : relates
        Chunk ||--o{ ChunkRelation : relates
        
        SourceFeedback {
            int id PK
            int year
            json answers
            datetime uploaded_at
        }
        
        Feedback {
            int id PK
            int source_id FK
            int year
            datetime answered_at
            string age
            string occupation
            string position
            bool first_time
            bool willing_to_help
            string headline
            float overall_sentiment
            bool is_coherent
            array main_topics
            string writing_style
            array detailed_topics_overall
            int response_length
            bool is_processed
            string processing_stage
            datetime created_at
        }
        
        FeedbackAnswer {
            int id PK
            int feedback_id FK
            string question_type
            text answer_text
            string headline
            float sentiment
            bool is_coherent
            array detailed_topics
            datetime created_at
        }
        
        Chunk {
            int id PK
            int feedback_id FK
            string chunk_type
            text text
            float sentiment
            array topics
            vector embedding
            datetime created_at
        }
        
        ChunkRelation {
            int id PK
            int source_chunk_id FK
            int target_chunk_id FK
            float confidence
            datetime created_at
        }
        
        Question {
            int id PK
            text text
            vector embedding
            int cache_hits
            datetime created_at
        }
        
        FeedbackChunkingStats {
            int id PK
            array feedback_ids
            int batch_count
            string llm_request_id
            string model
            string provider
            float duration_ms
            int prompt_tokens
            int completion_tokens
            int reasoning_tokens
            int total_tokens
            float cost
            string stage
            datetime created_at
        }

 PromptBuilder - разделение логики
 ================================

 Для обеспечения чистой архитектуры и возможности ручных workflows,
 построение промптов отделено от выполнения LLM запросов:

 .. mermaid::

     graph LR
         A[ChunkingService] -->|build_batch_prompt| B[LlmPrompt]
         B -->|execute_prompt| C[DeepSeekProvider]
         C --> D[Результаты]

         style A fill:#9f9,stroke:#333
         style B fill:#ff9,stroke:#333
         style C fill:#9f9,stroke:#333

 **Компоненты:**

 - **LlmPrompt** — dataclass с готовым промптом:
   - ``messages``: список сообщений для LLM
   - ``tool_schema``: JSON схема для function calling
   - ``metadata``: feedback_ids, stage, feedback_count

 - **PromptBuilder** — строит промпты без выполнения:
   - Используется в ``ChunkingService.build_batch_prompt()``
   - Тестируется без мока LLM

 - **DeepSeekProvider.execute_prompt()** — выполняет готовый промпт:
   - Принимает ``LlmPrompt``
   - Возвращает ``list[FeedbackResult]``

 **Преимущества:**
 - Построение промптов можно тестировать изолированно
 - Ручные workflows получают промпт и обрабатывают внешне
 - Централизованная логика для утилит разработки

 Многоэтапная обработка отзывов
 ==============================

Система использует двухэтапную архитектуру обработки отзывов для повышения качества анализа:

.. mermaid::

    graph LR
        A[Отзыв] -->|Этап 1| B[Базовое разбиение<br/>deepseek-chat]
        B -->|Этап 2| C[Детальный анализ<br/>deepseek-r1]
        C --> D[Чанки]

        style B fill:#9ff,stroke:#333
        style C fill:#9ff,stroke:#333

**Batch-обработка:**
Система поддерживает batch-обработку, где несколько отзывов обрабатываются за один LLM вызов.
Это позволяет LLM видеть связи между отзывами. Размер батча настраивается в ``config/settings.yaml``.

**Этап 1 (Stage 1):**
- Модель: ``stage1_model`` (по умолчанию ``deepseek/deepseek-chat``)
- Tool schema: ``stage1_chunking``
- Задачи: разбиение текста на смысловые чанки, определение типа, сентимента, уровень детализации
- Температура: ``stage1_temperature`` (по умолчанию 0.3)
- Reasoning effort: ``stage1_reasoning_effort`` (по умолчанию "low")
- Выходные данные:
  - ``chunks[]``: массив чанков (chunk_type, text, sentiment, topics)
  - ``answers_basics{}``: базовые характеристики ответов (sentiment, is_detailed)

**Этап 2 (Stage 2):**
- Модель: ``stage2_model`` (по умолчанию ``deepseek/deepseek-r1``)
- Tool schema: ``stage2_analysis``
- Задачи: генерация заголовков, ключевых тем, детального summary
- Температура: ``stage2_temperature`` (по умолчанию 0.5)
- Reasoning effort: ``stage2_reasoning_effort`` (по умолчанию "high")
- Входные данные: получает ``answers_basics`` из результатов stage1 для контекста
- Выходные данные:
  - ``answers_details{}``: заголовки и детальные темы для развёрнутых ответов
  - ``feedback_summary``: сводка по всему отзыву (headline, main_topics, writing_style, overall_sentiment)

**Автоматический запуск stage2:**
После успешного завершения stage1 автоматически запускается stage2 для тех же feedback_ids.
Stage2 обновляет существующие записи (headlines, detailed_topics), не создаёт новые чанки.

**Отладка:**
Логи отладки сохраняются в директории ``debug/`` с поддиректориями:

- ``debug/stage1/`` - промпты и ответы этапа 1 (prompt_*.json, response_*.json, reasoning_*.json, full_*.json, stats_*.json)
- ``debug/stage2/`` - промпты и ответы этапа 2

Debug файлы содержат:
- ``prompt_*.json`` - отправленный запрос к LLM
- ``response_*.json`` - ответ LLM (включая tool_calls)
- ``reasoning_*.json`` - reasoning модельки (если есть)
- ``full_*.json`` - полный ответ с parsed_json
- ``stats_*.json`` - статистика (токены, стоимость, время)

Блок-схема потока данных
=======================

.. mermaid::

    sequenceDiagram
        participant User as Пользователь
        participant Bot as Telegram бот
        participant RAG as RAG сервис
        participant LLM as DeepSeek API
        participant DB as PostgreSQL
        
        User->>Bot: Вопрос о отзывах
        Bot->>RAG: Передать вопрос
        RAG->>LLM: Получить эмбеддинг вопроса
        LLM-->>RAG: Вектор вопроса
        RAG->>DB: Векторный поиск (top-K)
        DB-->>RAG: Релевантные чанки
        RAG->>LLM: Запрос с контекстом
        LLM-->>RAG: Сгенерированный ответ
        RAG-->>Bot: Ответ
        Bot-->>User: Отправить ответ

Поток данных при загрузке CSV
=============================

.. mermaid::

    flowchart TD
        A[CSV файл] -->|upload| B[Веб-админка]
        B -->|async| C[Celery задача]
        C -->|parse| D[Парсинг CSV]
        D -->|save| E[(source_feedbacks<br/>архив)]
        D -->|save| F[(feedbacks<br/>нормализация)]
        F -->|trigger| G[Чанкинг задача]
        G -->|Stage 1| H[Базовое разбиение]
        H -->|Stage 2| I[Детальный анализ]
        I -->|save| J[(chunks)]
        J -->|trigger| K[Эмбеддинги задача]
        K -->|save| J
        
        style E fill:#f9f,stroke:#333
        style F fill:#f9f,stroke:#333
        style J fill:#f9f,stroke:#333

Стек технологий
================

- **Python 3.13** - основной язык разработки
- **FastAPI** - веб-фреймворк и админка
- **aiogram 3.x** - Telegram бот
- **SQLAlchemy 2.0** - ORM с async поддержкой
- **PostgreSQL + pgvector** - база данных и векторный поиск
- **Celery** - асинхронные задачи
- **Redis** - кэш и брокер сообщений
- **DeepSeek** - LLM для анализа и генерации (chat и reasoning модели)
- **Qwen** - модель для эмбеддингов
- **Prometheus** - метрики
- **structlog** - структурированное логирование

Структура проекта
=================

::

    app/
    ├── api/              # API эндпоинты (admin, metrics, health)
    ├── bot/              # Telegram бот
    ├── core/             # Конфигурация, логирование, безопасность
    ├── db/               # Модели SQLAlchemy, репозитории, миграции
    ├── llm/              # Интеграция с LLM (DeepSeek, OpenAI compatible)
    ├── services/         # Бизнес-логика (chunking, embeddings, RAG)
    ├── workers/          # Celery задачи
    └── utils/            # Утилиты (цвета, форматирование)

    config/
    ├── settings.yaml    # Основные настройки приложения
    └── prompts.yaml      # Промпты для LLM (multi-stage)

    templates/            # Jinja2 шаблоны для админки
    alembic_migrations/   # Миграции базы данных
    tools/                # Утилиты разработки (ручные workflows)

 Утилиты разработки
 ==================

 Утилиты в ``tools/`` предназначены для ручной обработки отзывов через LLM
 (разработка, отладка, тестирование промптов). Production workflow использует
 Celery tasks.

 **Основные утилиты:**

 - ``tools/prompts/generate_chunk_prompt.py`` — генерация промптов для LLM
 - ``tools/import/import_chunks.py`` — импорт результатов из LLM в БД

 **Принципы:**

 - Используют ``ChunkingService`` из основной кодовой базы
 - Не дублируют бизнес-логику
 - Обновляют ``processing_stage`` для синхронизации с production
 - Могут быть удалены при деплое

 Подробнее см. в ``DEVELOPER_GUIDE.md``.