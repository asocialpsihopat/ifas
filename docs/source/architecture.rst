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
            Frontend[React SPA<br/>Frontend] -->|REST API| API[FastAPI<br/>REST API /api/v1]
            Bot[Telegram бот<br/>aiogram] -->|REST API| API
            Admin[Веб-админка<br/>FastAPI] -->|async| Workers[Celery workers]
            API -->|async| DB[(PostgreSQL<br/>+pgvector)]
            Workers -->|async| DB
            API -->|async| LLM[LLM API]
            Workers -->|async| LLM
            Redis[(Redis)] -->|broker| Workers
        end
        
        style Frontend fill:#99f,stroke:#333
        style Bot fill:#9f9,stroke:#333
        style Admin fill:#9f9,stroke:#333
        style Workers fill:#9f9,stroke:#333
        style API fill:#6cf,stroke:#333
        style DB fill:#ff9,stroke:#333
        style Redis fill:#ff9,stroke:#333

**Компоненты:**

1. **React SPA (Frontend)**
   - Одностраничное приложение на React
   - Визуализация тем, чанков, облака тегов
   - Поиск и фильтрация по типу, сентименту, году
   - Все данные получает через REST API (/api/v1)

2. **Telegram бот (aiogram)**
   - Обрабатывает команды /help, /topics, /feedback_<id>, /search
   - Thin-клиент: все данные получает через REST API (/api/v1)
   - Не имеет прямого доступа к БД или LLM

3. **Веб-админка (FastAPI)**
   - HTTP Basic Auth для администраторов
   - Загрузка CSV файлов
   - Просмотр и удаление отзывов
   - Управление темами и вопросами

3. **Celery workers**
   - Обработка CSV загрузок
   - Многоэтапный чанкинг (Stage 1 и Stage 2)
   - Динамическая аккумуляция батчей в Redis
   - Генерация эмбеддингов

4. **PostgreSQL + pgvector**
   - Хранение отзывов, ответов и семантических чанков
   - Векторный поиск с использованием HNSW индексов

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

Многоэтапная обработка отзывов
==============================

Система использует конвейерную архитектуру для обеспечения высокого качества анализа при оптимальных затратах.

.. mermaid::

    graph LR
        A[Отзыв] -->|Stage 1: Extract| B[Чанки и сентимент<br/>deepseek-v4-flash]
        B -->|Stage 2: Analyze| C[Сводка и заголовки<br/>deepseek-v4-flash]
        C --> D[База знаний RAG]

        style B fill:#9ff,stroke:#333
        style C fill:#9ff,stroke:#333

**Динамический батчинг:**
Для снижения количества API-запросов отзывы группируются в батчи на основе количества токенов (алгоритм First Fit Decreasing). При потоковой загрузке используется Redis-буфер с flush по таймауту.

**Этап 1 (Stage 1 - Извлечение):**
*   **Задачи:** Разбиение текста на смысловые чанки, определение их типа, первичный сентимент.
*   **Модель:** ``deepseek/deepseek-v4-flash`` (reasoning effort: medium).

**Этап 2 (Stage 2 - Анализ):**
*   **Задачи:** Генерация эмоциональных заголовков, выделение детальных тем, суммаризация всего отзыва.
*   **Входные данные:** Получает результаты Stage 1 для обеспечения контекста.

Потоки данных (Data Flow)
========================

Архитектура хранения данных разделена на архивную и активную части.

.. mermaid::

    flowchart TD
        CSV[CSV файл] -->|Парсинг| SF[SourceFeedback<br/>Архив ответов]
        SF -->|Нормализация| FB[Feedback<br/>Основная запись]
        FB -->|LLM Stage 1| FA[FeedbackAnswer<br/>Метаданные ответов]
        FA -->|LLM Stage 1| CH[Chunks<br/>Семантические фрагменты]
        CH -->|Embedding| VP[Vector Search<br/>pgvector]

**Роли компонентов:**
*   **SourceFeedback:** Неизменяемый архив сырых данных из CSV. Единственный источник правды при инициализации.
*   **Feedback:** Основная сущность отзыва с агрегированными данными.
*   **FeedbackAnswer:** Результаты анализа конкретных ответов респондента.
*   **Chunks:** Атомарные фрагменты текста с векторами, используемые в RAG.

Стек технологий
================

- **Python 3.13** - основной язык разработки
- **FastAPI** - веб-фреймворк и админка
- **aiogram 3.x** - Telegram бот
- **SQLAlchemy 2.0** - асинхронная ORM
- **PostgreSQL + pgvector** - база данных и векторный поиск
- **Celery** - асинхронные задачи
- **Redis** - кэш и брокер сообщений
- **DeepSeek V4 Flash** - LLM для анализа и генерации
- **Qwen3-Embedding** - модель для эмбеддингов (dim=1024)
- **ONNX Runtime** - оптимизированный инференс модели реранкера
- **sentence-transformers CrossEncoder** - реализация реранкера ``DiTy/cross-encoder-russian-msmarco`` с ONNX-бэкендом
- **Prometheus** - мониторинг метрик
