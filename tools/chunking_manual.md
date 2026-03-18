# Ручное разбиение отзывов на чанки через LLM

Вспомогательная утилита для ручного тестирования и получения тестовых данных без использования DeepSeek API.

## Обзор

Утилита состоит из двух скриптов:

1. **generate_chunk_prompt.py** — экспортирует отзывы из таблицы `feedbacks` в формате, удобном для отправки в DeepSeek
2. **import_chunks.py** — импортирует результаты анализа из DeepSeek обратно в БД с логикой upsert (пересоздание чанков)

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
#    - Сохранить ответ как response.jsonl в ./test_data/

# 7. Скопировать файл в контейнер (из другого терминала)
docker-compose cp ./test_data/response.jsonl app:/app/test_data/

# 8. Импортировать (сначала проверить в dry-run)
docker-compose exec app python -m tools.import.import_chunks /app/test_data/response.jsonl --dry-run
docker-compose exec app python -m tools.import.import_chunks /app/test_data/response.jsonl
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
python -m tools.import.import_chunks response.jsonl --dry-run --db-host localhost
python -m tools.import.import_chunks response.jsonl --db-host localhost

# 6. Остановить БД
docker-compose down
```

## Использование скриптов

### generate_chunk_prompt.py

```bash
python -m tools.prompts.generate_chunk_prompt --first-id 1 [опции]

Опции:
  --first-id ID       Первый ID feedback для экспорта (диапазон)
  --last-id ID        Последний ID feedback (по умолчанию: first-id + 19)
  --ids IDS           Список ID через запятую (например: 1,5,10,15)
  -o, --output FILE   Путь для сохранения JSONL файла
  --raw               Режим для ручного копирования (без JSON)
  --db-host HOST      Хост БД (по умолчанию: из DATABASE_URL)

Примеры:
  # Экспорт 20 отзывов (с 1 по 20)
  python -m tools.prompts.generate_chunk_prompt --first-id 1 > prompts.jsonl

  # Экспорт 10 отзывов с сохранением в файл
  python -m tools.prompts.generate_chunk_prompt --first-id 5 --last-id 14 -o prompts.jsonl

  # Экспорт конкретных ID (через запятую)
  python -m tools.prompts.generate_chunk_prompt --ids 1,5,10,15 -o prompts.jsonl

  # Режим для ручного копирования
  python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 5 --raw > prompts.txt

  # С хост-машины (с подключением к localhost)
  python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 10 --db-host localhost -o prompts.jsonl
```

### import_chunks.py

```bash
python -m tools.import.import_chunks FILE [опции]

Позиционные аргументы:
  FILE              Путь к JSONL файлу с ответами LLM

Опции:
  --dry-run         Показать чанки без записи в БД
  --db-host HOST    Хост БД (по умолчанию: из DATABASE_URL)

Примеры:
  # Проверить результат без записи
  python -m tools.import.import_chunks response.jsonl --dry-run

  # Импортировать в базу данных
  python -m tools.import.import_chunks response.jsonl

  # С хост-машины (с подключением к localhost)
  python -m tools.import.import_chunks response.jsonl --dry-run --db-host localhost
  python -m tools.import.import_chunks response.jsonl --db-host localhost
```

## Форматы данных

### Источник данных

- **Таблица:** `feedbacks`
- **ID:** `feedback_id` в JSONL соответствует `Feedback.id` (не `raw_feedbacks.id`)
- **Ответы:** поле `answers` содержит словарь `{philosophy: str, praises: str, problems: str, solutions: str, proposals: str}`
- **Вопросы:** загружаются из `config/settings.yaml` (секция `csv.questions`)

### Входной файл для generate_chunk_prompt (генерируется автоматически)

```json
{"feedback_id": 1, "chunk_type": "philosophy", "question": "...", "answer": "...", "user_prompt": "..."}
{"feedback_id": 1, "chunk_type": "praises", "question": "...", "answer": "...", "user_prompt": "..."}
{"feedback_id": 1, "chunk_type": "problems", "question": "...", "answer": "...", "user_prompt": "..."}
{"feedback_id": 2, "chunk_type": "philosophy", "question": "...", "answer": "...", "user_prompt": "..."}
```

### Формат для отправки в DeepSeek

Скрипт генерирует:
1. **System prompt** — инструкции для LLM
2. **Function schema** — описание функции `analyze_chunks`
3. **User prompts** — промпты с вопросами и ответами

### Ожидаемый ответ от DeepSeek (JSONL)

`feedback_id` — ID из таблицы `feedbacks`.

Поддерживается два формата:

**Прямой формат:**
```json
{"feedback_id": 1, "chunk_type": "philosophy", "chunks": [{"text": "...", "sentiment": 0.8, "topics": ["атмосфера"]}]}
{"feedback_id": 1, "chunk_type": "praises", "chunks": [{"text": "...", "sentiment": -0.5, "topics": ["очереди"]}]}
```

**Формат function calling:**
```json
{"name": "analyze_chunks", "arguments": {"feedback_id": 1, "chunk_type": "philosophy", "chunks": [...]}}
```

## Типы чанков

Типы чанков загружаются из `config/settings.yaml` (секция `csv.questions`). По умолчанию:

| question_type | chunk_type (БД) | Описание |
|---------------|-----------------|----------|
| philosophy | философия | Философские размышления о фестивале |
| praises | похвала | Положительная обратная связь |
| problems | проблема | Отрицательная обратная связь |
| proposals | предложение | Идеи и предложения |
| solutions | решение | Понимание как решить проблему |

## Требования

- PostgreSQL с загруженными отзывами в таблице `feedbacks`
- Python 3.13+ (для запуска с хост-машины)
- Доступ к БД через переменные окружения или через параметр `--db-host`

## Логика импорта (upsert)

При импорте чанков выполняется следующая логика:

1. Для каждой записи из JSONL (`feedback_id`, `chunk_type`):
   - Находятся существующие чанки в БД с такой же парой `(feedback_id, chunk_type)`
   - Все найденные чанки удаляются
   - Создаются новые чанки из импорта

Это позволяет повторно запускать импорт и перезаписывать данные.

## Устранение проблем

### Ошибка "Не найден feedback"

Убедитесь, что в таблице `feedbacks` есть записи с указанным `id`. Параметр `--first-id` и `--last-id` работают с `Feedback.id`.

### Ошибка подключения к БД (сценарий 2)

При запуске с хост-машины используйте параметр `--db-host localhost`:
```bash
python -m tools.prompts.generate_chunk_prompt --first-id 1 --db-host localhost -o prompts.jsonl
python -m tools.import.import_chunks response.jsonl --db-host localhost
```

Убедитесь, что порт 5432 доступен и БД запущена.
