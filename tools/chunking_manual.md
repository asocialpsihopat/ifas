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

## Сценарии запуска

### Сценарий 1: Изнутри докер-контейнера

```bash
# 1. Поднять контейнер с базой данных
docker-compose up -d db

# 2. Зайти в контейнер app
docker-compose exec app bash

# 3. Сгенерировать промпты (сохраняем в test_data)
python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 10 -o /app/test_data/prompts.jsonl

# 4. Скопировать файл на хост (из другого терминала)
docker-compose cp app:/app/test_data/prompts.jsonl ./test_data/

# 5. Открыть deepseek.com в браузере, создать новый чат
#    Приложить файл prompts.jsonl к окну ввода

# 6. После получения ответа от DeepSeek:
#    - Сохранить ответ как response.json в ./test_data/

# 7. Скопировать файл в контейнер (из другого терминала)
docker-compose cp ./test_data/response.json app:/app/test_data/

# 8. Импортировать (сначала проверить в dry-run)
docker-compose exec app python -m tools.import.import_chunks /app/test_data/response.json --dry-run
docker-compose exec app python -m tools.import.import_chunks /app/test_data/response.json
```

### Сценарий 2: С хост-машины (только БД в контейнере)

```bash
# 1. Поднять только БД
docker-compose up -d db

# 2. Установить зависимости локально (требуется Python 3.13+)
pip install -e .

# 3. Сгенерировать промпты (с --db-host localhost)
python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 10 --db-host localhost -o prompts.jsonl

# 4. Обработать в DeepSeek (через браузер)

# 5. Импортировать (с --db-host localhost)
python -m tools.import.import_chunks response.json --dry-run --db-host localhost
python -m tools.import.import_chunks response.json --db-host localhost

# 6. Остановить БД
docker-compose down
```

## Использование скриптов

### generate_chunk_prompt.py

```bash
python -m tools.prompts.generate_chunk_prompt --first-id 1 [опции]

Опции:
  --first-id ID       Первый ID feedback для экспорта (диапазон)
  --last-id ID        Последний ID feedback (по умолчанию: first-id + 9)
  --ids IDS           Список ID через запятую (например: 1,5,10,15)
  -o, --output FILE   Путь для сохранения JSON файла
  --raw               Режим для ручного копирования (без JSON)
  --db-host HOST      Хост БД (по умолчанию: из DATABASE_URL)
  --stage STAGE       Этап: stage1 или stage2

Примеры:
  # Экспорт 10 отзывов (с 1 по 10)
  python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 10 -o prompts.jsonl

  # Экспорт конкретных ID
  python -m tools.prompts.generate_chunk_prompt --ids 1,5,10,15 -o prompts.jsonl

  # С хост-машины
  python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 10 --db-host localhost -o prompts.jsonl
```

### import_chunks.py

```bash
python -m tools.import.import_chunks FILE [опции]

Позиционные аргументы:
  FILE              Путь к JSON файлу с ответом LLM

Опции:
  --dry-run                Показать данные без записи в БД
  --db-host HOST           Хост БД (по умолчанию: из DATABASE_URL)
  --generate-embeddings    Генерировать эмбеддинги после импорта

Примеры:
  # Проверить результат без записи
  python -m tools.import.import_chunks response.json --dry-run

  # Импортировать в базу данных
  python -m tools.import.import_chunks response.json

  # Импортировать с генерацией эмбеддингов
  python -m tools.import.import_chunks response.json --generate-embeddings

  # С хост-машины
  python -m tools.import.import_chunks response.json --dry-run --db-host localhost
  python -m tools.import.import_chunks response.json --db-host localhost
```

## Источник данных

- **Таблица:** `feedbacks` и `feedback_answers`
- **ID:** `feedback_id` в JSON соответствует `Feedback.id`
- **Ответы:** загружаются из `FeedbackAnswer` (НЕ из `SourceFeedback`)
- **Вопросы:** загружаются из `config/settings.yaml` (секция `csv.questions`)

## Ожидаемый ответ от DeepSeek (JSON)

Формат с вложенным массивом feedbacks:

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
        },
        {
          "chunk_type": "problem",
          "text": "Длинные очереди в кафе",
          "sentiment": -0.6,
          "topics": ["очереди"]
        }
      ],
      "answers_basics": {
        "praise": {
          "sentiment": 0.8,
          "is_detailed": true
        },
        "problem": {
          "sentiment": -0.6,
          "is_detailed": false
        }
      }
    }
  ]
}
```

### Поля ответа:

| Поле | Тип | Описание |
|------|-----|---------|
| `feedback_id` | int | ID отзыва в БД |
| `chunks` | array | Массив чанков |
| `chunks[].chunk_type` | string | praise, problem, proposal, solution, vibe |
| `chunks[].text` | string | Текст чанка |
| `chunks[].sentiment` | float | Сентимент от -1 до 1 |
| `chunks[].topics` | array | Список тем (до 3) |
| `answers_basics` | object | Опционально, обновляет FeedbackAnswer |
| `answers_basics[].sentiment` | float | Сентимент ответа |
| `answers_basics[].is_detailed` | boolean | Развёрнутый ответ (→ is_coherent) |

## Типы чанков

Типы чанков загружаются из `config/settings.yaml` (секция `csv.questions`):

| question_type | chunk_type | Описание |
|---------------|------------|---------|
| vibe | vibe | Что такое «Бессонница» для вас? |
| praise | praise | Что было сделано особенно круто? |
| problem | problem | Что категорически не понравилось? |
| solution | solution | Понимание как решить проблему |
| proposal | proposal | Новые идеи для фестиваля |

## Требования

- PostgreSQL с загруженными отзывами в таблицах `feedbacks` и `feedback_answers`
- Python 3.13+ (для запуска с хост-машины)
- Доступ к БД через переменные окружения или через параметр `--db-host`

## Логика импорта

При импорте чанков выполняется следующая логика:

1. Для каждого feedback из JSON:
   - Удаляются все существующие чанки этого feedback из БД
   - Создаются новые чанки из импорта
   - Обновляются поля `FeedbackAnswer` из `answers_basics` (если указано)
   - Feedback получает `processing_stage = "completed"` и `is_processed = True`

2. Опционально генерируются эмбеддинги для новых чанков (с флагом `--generate-embeddings`)

Это позволяет повторно запускать импорт и перезаписывать данные.

## Устранение проблем

### Ошибка "Не найден feedback"

Убедитесь, что в таблице `feedbacks` есть записи с указанным `id`.

### Ошибка парсинга JSON

Проверьте, что JSON соответствует ожидаемому формату с массивом `feedbacks`.

### Ошибка подключения к БД (сценарий 2)

При запуске с хост-машины используйте параметр `--db-host localhost`:
```bash
python -m tools.prompts.generate_chunk_prompt --first-id 1 --db-host localhost -o prompts.jsonl
python -m tools.import.import_chunks response.json --db-host localhost
```

Убедитесь, что порт 5432 доступен и БД запущена.
