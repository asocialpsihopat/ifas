# Генерация промптов для LLM

Утилиты для генерации промптов и импорта результатов LLM-анализа.

## Структура

```
prompts/
├── generate_chunk_prompt.py  # Генерация промптов из БД
└── import_chunks.py         # Импорт результатов LLM в БД
```

## generate_chunk_prompt.py

Генерирует промпты для LLM из базы данных.

### Режимы работы

| Режим | Описание |
|-------|----------|
| **auto** (по умолчанию) | Все необработанные feedbacks, динамический батчинг |
| **manual** | Конкретные IDs, `--ids` или `--first-id/--last-id` |

### Режимы батчинга

| Режим | Аргумент | Описание |
|-------|----------|----------|
| **dynamic** (по умолчанию) | `--batch-mode dynamic` | FFD-оптимизация |
| **single** | `--batch-mode single` | 1 отзыв = 1 батч |
| **all** | `--batch-mode all` | Все отзывы в одном батче |

### Использование

```bash
# Auto: все необработанные, динамический батчинг
python -m tools.prompts.generate_chunk_prompt

# Все необработанные, каждый отдельно
python -m tools.prompts.generate_chunk_prompt --batch-mode single

# Все отзывы в одном батче
python -m tools.prompts.generate_chunk_prompt --batch-mode all

# Конкретные ID
python -m tools.prompts.generate_chunk_prompt --ids 1,2,3

# Диапазон
python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 10

# Stage 2
python -m tools.prompts.generate_chunk_prompt --stage stage2

# Только показать (dry-run)
python -m tools.prompts.generate_chunk_prompt --dry-run

# С лимитом
python -m tools.prompts.generate_chunk_prompt --limit 50

# С БД на хосте
python -m tools.prompts.generate_chunk_prompt --db-host localhost
```

### Выходные файлы

После генерации создаются файлы:
- `prompts/prompts_batch_001.json`
- `prompts/prompts_batch_002.json`
- `prompts/README.md` — метаданные и инструкции

### Формат файла промпта

```json
{
  "stage": "stage1",
  "feedback_count": 3,
  "feedback_ids": [1, 2, 3],
  "system_prompt": "...",
  "user_content": "...",
  "function_schema": {...},
  "feedbacks": [
    {
      "feedback_id": 1,
      "year": 2025,
      "answers": {...}
    }
  ]
}
```

## import_chunks.py

Импортирует результаты LLM-анализа в базу данных.

### Использование

```bash
# Импорт результатов stage1
python -m tools.import.import_chunks response.json --stage stage1

# Импорт результатов stage2
python -m tools.import.import_chunks response.json --stage stage2

# Dry-run
python -m tools.import.import_chunks response.json --dry-run

# С фильтром по ID
python -m tools.import.import_chunks response.json --feedback-ids 1,2,3

# С генерацией эмбеддингов
python -m tools.import.import_chunks response.json --generate-embeddings
```

### Ожидаемый формат JSON

```json
{
  "feedbacks": [
    {
      "feedback_id": 1,
      "chunks": [
        {"chunk_type": "praise", "text": "...", "sentiment": 0.8, "topics": ["атмосфера"]}
      ],
      "answers_basics": {
        "praise": {"sentiment": 0.8, "is_detailed": true}
      }
    }
  ]
}
```

## Workflow

1. **Генерация промптов:**
   ```bash
   python -m tools.prompts.generate_chunk_prompt --dry-run --limit 10
   python -m tools.prompts.generate_chunk_prompt --ids 1,2,3
   ```

2. **Копирование в LLM:**
   - Открыть `prompts_batch_XXX.json`
   - Скопировать `system_prompt` в системный промпт
   - Скопировать `user_content` в пользовательское сообщение
   - Использовать `function_schema` для function calling
   - Дождаться ответа и сохранить в `response_batch_XXX.json`

3. **Импорт результатов:**
   ```bash
   python -m tools.import.import_chunks response_batch_001.json --stage stage1
   ```
