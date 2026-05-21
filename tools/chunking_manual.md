# Ручное разбиение отзывов на чанки через LLM

Вспомогательная утилита для ручного тестирования и получения тестовых данных без использования DeepSeek API.

## Обзор

Утилита состоит из двух скриптов:

1. **generate_chunk_prompt.py** — генерирует промпты для LLM на основе данных из БД
2. **import_chunks.py** — импортирует результаты анализа из LLM обратно в БД

## Workflow

```
┌─────────────────┐     ┌──────────────┐     ┌─────────────┐     ┌────────────────┐
│  generate       │     │   DeepSeek   │     │   import    │     │     БД        │
│  chunk_prompt   │────▶│   (браузер)  │────▶│   chunks    │────▶│   (chunks)    │
└─────────────────┘     └──────────────┘     └─────────────┘     └────────────────┘
```

## Режимы работы

### Auto (по умолчанию)

Автоматически находит все необработанные отзывы и генерирует промпты.

```bash
# Все необработанные отзывы, динамический батчинг
python -m tools.prompts.generate_chunk_prompt

# С ограничением количества отзывов
python -m tools.prompts.generate_chunk_prompt --limit 50

# Для stage2 (детальный анализ)
python -m tools.prompts.generate_chunk_prompt --stage stage2
```

### Manual (конкретные ID)

Ручной выбор конкретных отзывов по ID или диапазону.

```bash
# По списку ID
python -m tools.prompts.generate_chunk_prompt --ids 1,2,3

# По диапазону
python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 10
```

## Режимы батчинга

| Режим | Аргумент | Описание |
|-------|----------|---------|
| **dynamic** (по умолчанию) | `--batch-mode dynamic` | FFD-оптимизация |
| **single** | `--batch-mode single` | 1 отзыв = 1 батч |
| **all** | `--batch-mode all` | Все отзывы в одном батче |

```bash
# Каждый отзыв отдельно
python -m tools.prompts.generate_chunk_prompt --batch-mode single

# Все в одном батче
python -m tools.prompts.generate_chunk_prompt --batch-mode all
```

## Сценарии запуска

### Сценарий 1: Auto-batch (рекомендуемый)

```bash
# 1. Поднять контейнер с базой данных
docker-compose up -d db

# 2. Зайти в контейнер app
docker-compose exec app bash

# 3. Сгенерировать промпты
python -m tools.prompts.generate_chunk_prompt --output-dir /app/prompts/

# 4. Скопировать файлы на хост (из другого терминала)
docker-compose cp app:/app/prompts/ ./prompts/

# 5. Открыть LLM в браузере, загрузить файл prompts_batch_001.json
#    После получения ответа — сохранить в response_batch_001.json

# 6. Импортировать
docker-compose exec app python -m tools.import.import_chunks /app/prompts/response_batch_001.json --dry-run
docker-compose exec app python -m tools.import.import_chunks /app/prompts/response_batch_001.json --stage stage1
```

### Сценарий 2: С хост-машины (только БД в контейнере)

```bash
# 1. Поднять только БД
docker-compose up -d db

# 2. Сгенерировать промпты
python -m tools.prompts.generate_chunk_prompt --db-host localhost --output-dir ./prompts/

# 3. Обработать в LLM (через браузер)

# 4. Импортировать
python -m tools.import.import_chunks response.json --dry-run --db-host localhost
python -m tools.import.import_chunks response.json --db-host localhost

# 5. Остановить БД
docker-compose down
```

## Формат выходных файлов

После генерации создаются файлы:
- `prompts/prompts_batch_001.json`
- `prompts/prompts_batch_002.json`
- `prompts/README.md` — метаданные и инструкции

### Структура prompts_batch_XXX.json

```json
{
  "stage": "stage1",
  "feedback_count": 3,
  "feedback_ids": [1, 2, 3],
  "system_prompt": "...",
  "user_content": "...",
  "function_schema": {...},
  "feedbacks": [...]
}
```

## Использование скриптов

### generate_chunk_prompt.py

```bash
python -m tools.prompts.generate_chunk_prompt [опции]

Опции:
  --ids IDS              Список ID через запятую
  --first-id ID          Первый ID диапазона
  --last-id ID           Последний ID диапазона
  --batch-mode MODE      Режим батчинга: dynamic/single/all
  --stage STAGE          Этап: stage1 или stage2
  --output-dir DIR       Директория для сохранения
  --limit N              Макс. количество отзывов (auto)
  --dry-run              Показать без сохранения
  --force                Игнорировать ошибки верификации
  --db-host HOST         Хост БД

Примеры:
  python -m tools.prompts.generate_chunk_prompt
  python -m tools.prompts.generate_chunk_prompt --ids 1,2,3
  python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 10
  python -m tools.prompts.generate_chunk_prompt --batch-mode single
  python -m tools.prompts.generate_chunk_prompt --stage stage2
  python -m tools.prompts.generate_chunk_prompt --dry-run
```

### import_chunks.py

```bash
python -m tools.import.import_chunks FILE [опции]

Позиционные аргументы:
  FILE              Путь к JSON файлу с ответом LLM

Опции:
  --stage STAGE              Этап: stage1 или stage2
  --feedback-ids IDS          Фильтр по ID через запятую
  --dry-run                  Показать без записи в БД
  --generate-embeddings      Генерировать эмбеддинги
  --db-host HOST             Хост БД

Примеры:
  python -m tools.import.import_chunks response.json --dry-run
  python -m tools.import.import_chunks response.json --stage stage1
  python -m tools.import.import_chunks response.json --generate-embeddings
```

## Источник данных

- **Таблица:** `feedbacks` и `feedback_answers`
- **ID:** `feedback_id` в JSON соответствует `Feedback.id`
- **Ответы:** загружаются из `FeedbackAnswer`
- **Критерии выбора:**
  - stage1: `processing_stage IS NULL OR processing_stage = 'stage1'`
  - stage2: `processing_stage = 'stage1' OR processing_stage = 'stage2'`

## Ожидаемый ответ от LLM

### Stage 1

```json
{
  "feedbacks": [
    {
      "feedback_id": 1,
      "chunks": [
        {
          "chunk_type": "praise",
          "text": "Отличная атмосфера на фестивале",
          "sentiment": 0.8,
          "topics": ["атмосфера"]
        }
      ],
      "answers_basics": {
        "praise": {
          "sentiment": 0.8,
          "is_detailed": true
        }
      }
    }
  ]
}
```

### Stage 2

```json
{
  "feedbacks": [
    {
      "feedback_id": 1,
      "answers_details": {
        "praise": {
          "headline": "Незабываемая атмосфера",
          "detailed_topics": ["люди", "музыка"]
        }
      },
      "feedback_summary": {
        "headline": "В целом положительный опыт",
        "main_topics": ["атмосфера", "музыка"],
        "writing_style": "восторженный",
        "overall_sentiment": 0.7
      }
    }
  ]
}
```

## Типы чанков

| chunk_type | Описание |
|------------|---------|
| personal | Что такое «Бессонница» для вас? |
| praise | Что было сделано особенно круто? |
| problem | Что категорически не понравилось? |
| solution | Понимание как решить проблему |
| proposal | Новые идеи для фестиваля |

## Требования

- PostgreSQL с загруженными отзывами в таблицах `feedbacks` и `feedback_answers`
- Python 3.13+
- Доступ к БД через переменные окружения или через параметр `--db-host`

## Устранение проблем

### Ошибка "Отзывы не найдены"

Все отзывы уже обработаны. Проверьте статус в БД:

```sql
SELECT processing_stage, COUNT(*) FROM feedbacks GROUP BY processing_stage;
```

### Ошибка парсинга JSON

Проверьте, что JSON соответствует ожидаемому формату с массивом `feedbacks`.

### Ошибка подключения к БД

При запуске с хост-машины используйте параметр `--db-host localhost`:

```bash
python -m tools.prompts.generate_chunk_prompt --db-host localhost --output-dir ./prompts/
python -m tools.import.import_chunks response.json --db-host localhost
```
