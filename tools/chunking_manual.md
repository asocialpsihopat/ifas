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

### Auto-batch (по умолчанию)

Автоматически находит все отзывы без чанков, разбивает на батчи по токенам, сохраняет каждый батч в отдельный файл.

```bash
# Сгенерировать промпты для всех необработанных отзывов
python -m tools.prompts.generate_chunk_prompt

# С ограничением количества отзывов
python -m tools.prompts.generate_chunk_prompt --limit 50

# Для stage2 (детальный анализ)
python -m tools.prompts.generate_chunk_prompt --stage stage2

# В указанную директорию
python -m tools.prompts.generate_chunk_prompt --output-dir ./prompts

# Принудительно (игнорировать несоответствия)
python -m tools.prompts.generate_chunk_prompt --force
```

**Критерии выбора отзывов:**
- `processing_stage IS NULL` — никогда не запускался
- `processing_stage = 'stage1'` — stage1 отправлен в LLM, но не завершён

**Верификация:** перед генерацией проверяется, что у выбранных отзывов действительно нет чанков в БД. Если найдено несоответствие — выдаётся ошибка с подробностями. Флаг `--force` позволяет продолжить.

**Формат файлов:** `prompts_batch_001.jsonl`, `prompts_batch_002.jsonl` и т.д. Каждый файл содержит один батч, оптимально подобранный по количеству токенов.

### Manual режим (ручной выбор)

Ручной выбор конкретных отзывов по ID или диапазону. Один файл на выходе.

```bash
# По списку ID
python -m tools.prompts.generate_chunk_prompt --ids 1,5,10,15

# По диапазону
python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 10

# В файл
python -m tools.prompts.generate_chunk_prompt --ids 1,2,3 -o prompts.jsonl

# Режим для ручного копирования
python -m tools.prompts.generate_chunk_prompt --ids 1,2,3 --raw
```

## Сценарии запуска

### Сценарий 1: Auto-batch (рекомендуемый)

```bash
# 1. Поднять контейнер с базой данных
docker-compose up -d db

# 2. Зайти в контейнер app
docker-compose exec app bash

# 3. Сгенерировать промпты (auto-batch)
python -m tools.prompts.generate_chunk_prompt --output-dir /app/test_data/

# 4. Скопировать файлы на хост (из другого терминала)
docker-compose cp app:/app/test_data/ ./test_data/

# 5. Открыть deepseek.com в браузере, создать новый чат
#    Приложить файл prompts_batch_001.jsonl к окну ввода
#    После получения ответа — импортировать, затем следующий батч

# 6. Импортировать (сначала проверить в dry-run)
docker-compose exec app python -m tools.import.import_chunks /app/test_data/response_001.json --dry-run
docker-compose exec app python -m tools.import.import_chunks /app/test_data/response_001.json
```

### Сценарий 2: С хост-машины (только БД в контейнере)

```bash
# 1. Поднять только БД
docker-compose up -d db

# 2. Установить зависимости локально (требуется Python 3.13+)
pip install -e .

# 3. Сгенерировать промпты (auto-batch)
python -m tools.prompts.generate_chunk_prompt --db-host localhost --output-dir ./prompts

# 4. Обработать в DeepSeek (через браузер)

# 5. Импортировать
python -m tools.import.import_chunks response.json --dry-run --db-host localhost
python -m tools.import.import_chunks response.json --db-host localhost

# 6. Остановить БД
docker-compose down
```

## Использование скриптов

### generate_chunk_prompt.py

```bash
python -m tools.prompts.generate_chunk_prompt [опции]

Опции:
  --ids IDS           Список ID через запятую (manual режим)
  --first-id ID       Первый ID feedback для диапазона (manual режим)
  --last-id ID        Последний ID (по умолчанию: first-id + 9)
  --output-dir DIR    Директория для сохранения (auto-batch режим, по умолчанию: .)
  -o, --output FILE   Путь для сохранения JSONL файла (manual режим)
  --limit N           Максимальное количество отзывов (auto-batch режим)
  --raw               Режим для ручного копирования (manual режим)
  --db-host HOST      Хост БД (по умолчанию: из DATABASE_URL)
  --stage STAGE       Этап: stage1 или stage2
  --force             Игнорировать ошибки верификации

Примеры:
  # Auto-batch для всех необработанных отзывов
  python -m tools.prompts.generate_chunk_prompt

  # Auto-batch с ограничением
  python -m tools.prompts.generate_chunk_prompt --limit 50

  # Экспорт 10 отзывов (manual режим)
  python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 10 -o prompts.jsonl

  # Экспорт конкретных ID (manual режим)
  python -m tools.prompts.generate_chunk_prompt --ids 1,5,10,15 -o prompts.jsonl

  # С хост-машины
  python -m tools.prompts.generate_chunk_prompt --db-host localhost --output-dir ./prompts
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

### Ошибка "Отзывы для обработки не найдены"

Все отзывы уже обработаны. Проверьте статус в БД:
```sql
SELECT processing_stage, COUNT(*) FROM feedbacks GROUP BY processing_stage;
```

### Ошибка несоответствия processing_stage и чанков

Некоторые отзывы имеют `processing_stage = 'stage1'`, но чанки уже есть в БД. Это может произойти если:
- Импорт чанков был выполнен вручную, но `processing_stage` не обновлён
- Произошёл сбой при обработке

Решение:
- Исправить `processing_stage` вручную в БД
- Или использовать `--force` для продолжения

### Ошибка парсинга JSON

Проверьте, что JSON соответствует ожидаемому формату с массивом `feedbacks`.

### Ошибка подключения к БД (сценарий 2)

При запуске с хост-машины используйте параметр `--db-host localhost`:
```bash
python -m tools.prompts.generate_chunk_prompt --db-host localhost --output-dir ./prompts
python -m tools.import.import_chunks response.json --db-host localhost
```

Убедитесь, что порт 5432 доступен и БД запущена.
