###############################################################################
# Архитектура системы
###############################################################################

Обзор архитектуры системы анализа отзывов Insomnia (IFAS).

Модель C4
=========

C4 модель — это иерархическая система для визуализации архитектуры
программного обеспечения на четырех уровнях: Контекст, Контейнер,
Компонент, Код.

Уровень 1: Контекст (Context)
-------------------------------

.. mermaid::

    graph TD
        Guest[Гость фестиваля] -->|заполняет| Form[Форма обратной связи]
        Form -->|CSV| System[IFAS]
        Organizer[Организатор] -->|вопросы| Telegram[Telegram бот]
        Organizer -->|управление| Web[Веб-админка]
        System -->|запросы| LLM[LLM Provider<br/>(OpenRouter)]

        style System fill:#f9f,stroke:#333,stroke-width:2px
        style LLM fill:#ff9,stroke:#333,stroke-width:2px

**Описание:**

- **Гость** заполняет форму обратной связи на фестивале
- Данные экспортируются в CSV и загружаются в систему
- **Организаторы** задают вопросы через Telegram бот
- **Организаторы** управляют данными через веб-админку (React SPA)
- Система использует LLM через OpenRouter для анализа отзывов

Уровень 2: Контейнер (Container)
--------------------------------

.. mermaid::

    graph TB
        subgraph "Insomnia Feedback Analysis System"
            Frontend[React SPA<br/>Frontend] -->|/api/*| API[FastAPI<br/>JSON API]
            Frontend -->|/api/admin/*| AdminAPI[JSON Admin API<br/>FastAPI]
            Bot[Telegram бот<br/>aiogram] -->|/api/*| API
            AdminAPI -->|SQL| DB[(PostgreSQL<br/>+pgvector)]
            AdminAPI -->|HTTP| Workers[Celery workers]
            API -->|async| DB
            Workers -->|async| DB
            Workers -->|LLM API| LLM[OpenRouter]
            Redis[(Redis)] -->|broker| Workers
        end

        style Frontend fill:#99f,stroke:#333
        style Bot fill:#9f9,stroke:#333
        style AdminAPI fill:#6cf,stroke:#333
        style Workers fill:#9f9,stroke:#333
        style API fill:#6cf,stroke:#333
        style DB fill:#ff9,stroke:#333
        style Redis fill:#ff9,stroke:#333

**Компоненты:**

1. **React SPA (Frontend)**
   - Одностраничное приложение на React + TypeScript
   - Публичные страницы: поиск, отзывы, темы
   - Админ-панель: 13 страниц (логин, дашборд, отзывы, батчи,
     статистика, метрики, темы, вопросы, загрузка CSV)
   - Аутентификация админки: JWT Bearer Token

2. **Telegram бот (aiogram)**
   - Обрабатывает команды /help, /topics, /feedback_<id> и RAG-диалоги
   - Получает данные через REST API (/api/*)

3. **JSON Admin API (FastAPI)**
   - 18 эндпоинтов под префиксом /api/admin
   - JWT-аутентификация (HS256, 24ч)
   - Pydantic-схемы для всех ответов
   - Замена legacy Jinja2-админки

4. **Celery workers**
   - Обработка CSV загрузок
   - Многоэтапный чанкинг (Stage 1 и Stage 2)
   - Динамическая аккумуляция батчей в Redis
   - Генерация эмбеддингов

5. **PostgreSQL + pgvector**
   - Хранение отзывов, ответов и семантических чанков
   - Векторный поиск с использованием HNSW индексов

6. **Redis**
   - Брокер Celery
   - Кэш поиска
   - Буфер батчей (BatchAccumulator)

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

Аутентификация админ-панели
============================

- **JWT (JSON Web Token)**: модуль ``app/core/auth.py``
- Алгоритм: HS256, HMAC-ключ из ``admin_password`` + соль ``"ifas-jwt-salt"``
- Токен живёт 24 часа, payload: ``{sub: "admin", role: "admin", iat, exp}``
- FastAPI-зависимость ``verify_admin_token()`` — HTTPBearer, возвращает 401 при ошибке
- Логин: ``POST /api/admin/login`` — сравнение пароля через ``secrets.compare_digest()``
- Legacy: HTTP Basic Auth (``app/api/admin.py`` — не используется)

Модели данных
=============

.. mermaid::

    erDiagram
        SourceFeedback ||--|| Feedback : "1:1"
        Feedback ||--o{ FeedbackAnswer : has
        Feedback ||--o{ Chunk : produces
        Chunk ||--o{ ChunkTopic : has
        Feedback ||--o{ FeedbackChunkingStats : tracks
        Feedback ||--o{ Batch : belongs
        Batch ||--o{ Feedback : contains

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
            int response_length
            bool is_processed
            string processing_stage
            int batch_id FK
            datetime created_at
        }

        FeedbackAnswer {
            int id PK
            int feedback_id FK
            string question_type
            text answer_text
            string headline
            float sentiment
            bool is_detailed
            array detailed_topics
            datetime created_at
        }

        Chunk {
            int id PK
            int feedback_id FK
            string chunk_type
            text chunk_text
            float sentiment
            vector embedding
            text reasoning_text
            datetime created_at
        }

        ChunkTopic {
            int id PK
            int chunk_id FK
            string display_name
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
            int feedback_id FK
            string stage
            string model
            int prompt_tokens
            int completion_tokens
            int reasoning_tokens
            total_tokens
            float cost_usd
            float duration_ms
        }

Многоэтапная обработка отзывов
===============================

Система использует конвейерную архитектуру для обеспечения высокого
качества анализа при оптимальных затратах.

.. mermaid::

    graph LR
        A[Отзыв] -->|Stage 1: Extract| B[Чанки и сентимент<br/>deepseek-v4-flash]
        B -->|Stage 2: Analyze| C[Сводка и заголовки<br/>deepseek-v4-flash]
        C --> D[База знаний RAG]

        style B fill:#9ff,stroke:#333
        style C fill:#9ff,stroke:#333

**Динамический батчинг:** Для снижения количества API-запросов отзывы
группируются в батчи на основе количества токенов (алгоритм First Fit
Decreasing). При потоковой загрузке используется Redis-буфер с flush
по таймауту.

**Этап 1 (Stage 1 — Извлечение):**

* **Задачи:** Разбиение текста на смысловые чанки, определение их типа,
  первичный сентимент.
* **Модель:** ``deepseek/deepseek-v4-flash`` (reasoning effort: medium).

**Этап 2 (Stage 2 — Анализ):**

* **Задачи:** Генерация эмоциональных заголовков, выделение детальных тем,
  суммаризация всего отзыва.
* **Входные данные:** Получает результаты Stage 1 для обеспечения контекста.

Потоки данных (Data Flow)
=========================

.. mermaid::

    flowchart TD
        CSV[CSV файл] -->|Парсинг| SF[SourceFeedback<br/>Архив ответов]
        SF -->|Нормализация| FB[Feedback<br/>Основная запись]
        FB -->|FFD-батчинг| B[Batch<br/>Группа отзывов]
        B -->|LLM Stage 1| CH[Chunks<br/>Семантические фрагменты]
        CH -->|Domain Event| EMB[Embedding<br/>Qwen3-Embedding-8B]
        EMB -->|1024-dim| VP[Vector Search<br/>pgvector HNSW]
        FB -->|Stage 2| FA[FeedbackAnswer<br/>headline, detailed_topics]

**Роли компонентов:**

* **SourceFeedback:** Неизменяемый архив сырых данных из CSV.
* **Feedback:** Основная сущность отзыва с агрегированными данными.
* **FeedbackAnswer:** Результаты анализа конкретных ответов респондента.
* **Chunks:** Атомарные фрагменты текста с векторами, используемые в RAG.
* **Batch:** Группа отзывов для LLM-обработки (FFD-алгоритм).

Стек технологий
================

- **Python 3.13** — основной язык разработки
- **FastAPI** — веб-фреймворк и JSON API
- **React 19 + TypeScript** — фронтенд и админ-панель
- **Tailwind CSS v4** — стилизация
- **aiogram 3.x** — Telegram бот
- **SQLAlchemy 2.0** — асинхронная ORM
- **PostgreSQL + pgvector** — база данных и векторный поиск
- **Celery** — асинхронные задачи
- **Redis** — кэш, брокер, буферы
- **DeepSeek V4 Flash** — LLM для анализа и генерации (через OpenRouter)
- **Qwen3-Embedding** — модель для эмбеддингов (dim=1024)
- **ONNX Runtime** — оптимизированный инференс модели реранкера
- **sentence-transformers CrossEncoder** — реранкер
  ``DiTy/cross-encoder-russian-msmarco`` с ONNX-бэкендом
- **Prometheus** — мониторинг метрик
- **Docker** — контейнеризация (Debian 13 slim)
