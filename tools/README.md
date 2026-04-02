# Tools

Утилиты для разработки и отладки. Эти скрипты не нужны в продакшене и не устанавливаются в Docker образ.

## Архитектура

Tools используют общую инфраструктуру:
- `tools/common.py` — управление сессиями БД
- `tools/config.py` — доступ к конфигурации
- `tools/repositories.py` — методы для работы с данными
- `app/services/chunking.py` — сервисы (`EmbeddingService`, `ChunkingService`)

**Важно:** НЕ используйте `SourceFeedback` как источник данных. Это архивная таблица.

## Структура

```
tools/
├── common.py           # Управление сессиями БД
├── config.py          # Доступ к конфигурации
├── repositories.py     # Repository-подобные методы
├── embeddings/        # Работа с эмбеддингами
├── import/            # Импорт данных
├── analysis/         # Анализ данных
├── prompts/          # Генерация промптов
└── utils/            # Разные утилиты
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
python -m tools.import.import_chunks response.json
python -m tools.import.import_chunks response.json --generate-embeddings

# Исправление булевых полей из CSV
python -m tools.import.import_boolean_from_csv sample.csv --dry-run
python -m tools.import.import_boolean_from_csv sample.csv --apply

# Исправление булевых полей из архива (SourceFeedback)
python -m tools.import.fix_boolean_fields --dry-run
python -m tools.import.fix_boolean_fields --apply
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

```bash
# Генерация промптов для LLM
python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 10 -o prompts.jsonl

# Режим для ручного копирования
python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 3 --raw > prompts.txt
```

## Utils

```bash
# Замена текста в темах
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
