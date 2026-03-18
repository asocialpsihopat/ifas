# Tools

Утилиты для разработки и отладки. Эти скрипты не нужны в продакшене и не устанавливаются в Docker образ.

## Структура

```
tools/
├── embeddings/      # Работа с эмбеддингами
├── import/          # Импорт данных
├── analysis/        # Анализ данных
├── prompts/        # Генерация промптов
└── utils/          # Разные утилиты
```

## Использование

Скрипты запускаются как модули Python:

```bash
# Генерация эмбеддингов
python -m tools.embeddings.generate_embeddings
python -m tools.embeddings.clear_embeddings
python -m tools.embeddings.check_embeddings_normalized

# Импорт данных
python -m tools.import.import_chunks
python -m tools.import.fix_boolean_fields
python -m tools.import.import_boolean_from_csv

# Анализ
python -m tools.analysis.analyze_topics
python -m tools.analysis.analyze_feedback_stats
python -m tools.analysis.find_similar_topics

# Генерация промптов
python -m tools.prompts.generate_chunk_prompt

# Утилиты
python -m tools.utils.replace_topics
python -m tools.utils.compare_embeddings
```

## Опции

Большинство скриптов поддерживают:
- `--db-host HOST` - подключение к локальной БД вместо Docker
- `--dry-run` - показать что будет сделано без выполнения
- `--help` - справка

## Примеры

```bash
# Генерация эмбеддингов с локальной БД
python -m tools.embeddings.generate_embeddings --db-host localhost

# Очистка эмбеддингов (dry-run)
python -m tools.embeddings.clear_embeddings --dry-run

# Импорт чанков из LLM ответа
python -m tools.import.import_chunks response.jsonl --dry-run
```

## Тестовая база данных

Для разработки доступна отдельная тестовая БД:

```bash
# Запуск тестовой БД
docker compose up db-test -d

# DATABASE_URL для тестовой БД
DATABASE_URL="postgresql+asyncpg://ifas:ifas_password@localhost:5433/ifas"
```
