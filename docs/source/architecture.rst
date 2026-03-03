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

3. **Celery workers**
   - Обработка CSV загрузок
   - Разбиение отзывов на чанки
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
        D -->|save| E[(raw_feedbacks)]
        E -->|trigger| F[Чанкинг задача]
        F -->|LLM| G[Разбиение на чанки]
        G -->|LLM| H[Генерация эмбеддингов]
        H -->|save| I[(chunks)]
        
        style E fill:#f9f,stroke:#333
        style I fill:#f9f,stroke:#333

Стек технологий
===============

- **Python 3.13** - основной язык разработки
- **FastAPI** - веб-фреймворк и админка
- **aiogram 3.x** - Telegram бот
- **SQLAlchemy 2.0** - ORM
- **PostgreSQL + pgvector** - база данных и векторный поиск
- **Celery** - асинхронные задачи
- **Redis** - кэш и брокер сообщений
- **DeepSeek** - LLM для анализа и генерации
- **Prometheus** - метрики
- **structlog** - структурированное логирование
