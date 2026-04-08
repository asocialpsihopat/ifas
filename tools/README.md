# Tools

Утилиты для разработки и отладки. Эти скрипты не нужны в продакшене и не устанавливаются в Docker образ.

## Архитектура

Tools используют общую инфраструктуру:
- `tools/common.py` — управление сессиями БД (`create_tool_session_maker`)
- `tools/config.py` — доступ к конфигурации
- `tools/repositories.py` — Repository-подобные методы
- `app/services/chunking.py` — сервисы (`EmbeddingService`, `ChunkingService`)
- `app/llm/deepseek/response_parser.py` — централизованный парсинг LLM-ответов

**Важно:**
- Все настройки из `config/settings.yaml` — нет хардкода
- Делегация в основной код — минимум дублирования
- `tools.common.create_tool_session_maker()` для всех подключений к БД

## Структура

```
tools/
├── common.py              # Управление сессиями БД
├── config.py              # Доступ к конфигурации
├── repositories.py        # Repository-подобные методы
├── embeddings/
│   ├── generate_embeddings.py     # Генерация эмбеддингов
│   ├── clear_embeddings.py        # Очистка эмбеддингов
│   ├── check_embeddings_normalized.py  # Проверка нормализации
│   └── test_batching.py           # Тестирование батчинга
├── import/
│   └── import_chunks.py           # Импорт результатов LLM
├── analysis/
│   ├── analyze_feedback_stats.py  # Статистика feedbacks
│   ├── analyze_topics.py          # Анализ тем
│   └── find_similar_topics.py     # Поиск похожих тем
├── prompts/
│   ├── generate_chunk_prompt.py    # Генерация промптов
│   └── README.md                  # Документация
└── utils/
    ├── compare_embeddings.py      # Сравнение эмбеддингов
    └── replace_topics.py         # Замена текста в темах
```

## Быстрый старт

```bash
# Все утилиты запускаются как модули Python
python -m tools.<category>.<script_name> [options]
```

## Embeddings

```bash
# Генерация эмбеддингов (батч из конфига)
python -m tools.embeddings.generate_embeddings

# Генерация с кастомным размером батча
python -m tools.embeddings.generate_embeddings --batch-size 50

# Очистка всех эмбеддингов
python -m tools.embeddings.clear_embeddings --dry-run
python -m tools.embeddings.clear_embeddings --apply

# Проверка нормализации эмбеддингов
python -m tools.embeddings.check_embeddings_normalized

# Тестирование батчинга
python -m tools.embeddings.test_batching
```

## Import

```bash
# Импорт чанков из LLM ответа
python -m tools.import.import_chunks response.json --dry-run
python -m tools.import.import_chunks response.json --stage stage1
python -m tools.import.import_chunks response.json --stage stage2
python -m tools.import.import_chunks response.json --generate-embeddings
```

## Analysis

```bash
# Анализ статистики отзывов
python -m tools.analysis.analyze_feedback_stats

# Анализ тем
python -m tools.analysis.analyze_topics

# Поиск похожих тем
python -m tools.analysis.find_similar_topics
```

## Prompts

См. `prompts/README.md` для подробной документации.

```bash
# Auto: все необработанные, динамический батчинг
python -m tools.prompts.generate_chunk_prompt

# Конкретные ID
python -m tools.prompts.generate_chunk_prompt --ids 1,2,3

# Диапазон
python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 10

# Stage 2
python -m tools.prompts.generate_chunk_prompt --stage stage2

# Только показать (dry-run)
python -m tools.prompts.generate_chunk_prompt --dry-run
```

## Utils

```bash
# Замена текста в темах
python -m tools.utils.replace_topics --search волонтер --replace волонтёр --dry-run
python -m tools.utils.replace_topics --search волонтер --replace волонтёр --apply

# Сравнение эмбеддингов
python -m tools.utils.compare_embeddings 1 --top-k 5
```

## Опции

Большинство скриптов поддерживают:
- `--db-host HOST` — подключение к локальной БД вместо Docker
- `--dry-run` — показать что будет сделано без выполнения
- `--help` — справка

## Примеры

```bash
# С хост-машины (БД в Docker)
python -m tools.embeddings.generate_embeddings --db-host localhost --dry-run

# С кастомным размером батча
python -m tools.embeddings.generate_embeddings --batch-size 100

# Импорт чанков
python -m tools.import.import_chunks response.json --db-host localhost
python -m tools.import.import_chunks response.json --db-host localhost --generate-embeddings
```

## Тестовая база данных

Для разработки доступна отдельная тестовая БД:

```bash
# Запуск тестовой БД
docker compose up db-test -d

# DATABASE_URL для тестовой БД
DATABASE_URL="postgresql+asyncpg://ifas:ifas_password@localhost:5433/ifas"
```
