# Tools — Утилиты для оценки поиска

## compare_search_methods.py

Скрипт для сравнительного тестирования методов поиска.

### Использование

```bash
python tools/compare_search_methods.py --query "ваш запрос" [опции]
```

### Опции

| Параметр | Описание | По умолчанию |
|----------|-----------|--------------|
| `--query TEXT` | Текст запроса (обязательно) | — |
| `--methods LIST` | Методы через запятую: vector_only,bm25_only,hybrid,hybrid_rerank | все четыре |
| `--top-k INT` | Количество результатов для вывода | 10 |
| `--rrf-k INT` | Константа k для RRF | 60 |
| `--rerank-limit INT` | Количество чанков для реранкинга (по умолчанию 50) | 50 |
| `--verbose` | Выводить полный текст чанков | false |
| `--output FILE` | Сохранить результаты в JSON | — |
| `--db-host` | Хост PostgreSQL (переопределяет настройки) | из настроек |
| `--db-port` | Порт PostgreSQL (переопределяет настройки) | из настроек |

### Методы поиска

1. **vector_only** — только векторный поиск (pgvector через EmbeddingService)
2. **bm25_only** — только полнотекстовый поиск (BM25Index)
3. **hybrid** — гибридный поиск с RRF (Reciprocal Rank Fusion)
4. **hybrid_rerank** — гибридный поиск + реранкинг (Qwen3Reranker)

### Особенности реранкинга

Параметр `--rerank-limit` ограничивает количество чанков, отправляемых на реранкинг.
По умолчанию 50 (вместо 500), так как реранкер не справляется с большой нагрузкой.
Результаты реранкинга всё равно ограничиваются `--top-k` при выводе.

### Примеры

```bash
# Сравнение всех методов
python tools/compare_search_methods.py --query "атмосфера на фестивале"

# Только векторный и BM25 с кастомным k
python tools/compare_search_methods.py --query "музыка" --methods vector_only,bm25_only --rrf-k 100

# С подробным выводом и сохранением в JSON
python tools/compare_search_methods.py --query "проблемы" --verbose --output results.json
```

### Вывод

Скрипт выводит:
- Таблицу результатов для каждого метода (rank, chunk_id, score, тип, сентимент, текст)
- Параллельную таблицу сравнения (для сопоставления результатов)
- Сводную таблицу (время выполнения, пересечения между методами)

### Особенности

- Замеры времени через `time.perf_counter()` (в миллисекундах)
- RRF функция вынесена отдельно с настраиваемым параметром k
- Работает напрямую с компонентами (не использует SearchService)
- Поддержка реранкинга через Qwen3Reranker (если доступен)

---

## evaluate_search.py

Инструмент для ручной оценки качества гибридного поиска.

### Использование

```bash
python tools/evaluate_search.py --query "ваш запрос" [опции]
```

### Опции

| Параметр | Описание | По умолчанию |
|----------|----------|--------------|
| `--query TEXT` | Текст запроса (обязательно) | — |
| `--mode MODE` | analytics или quick | analytics |
| `--type TYPE` | praise, problem, solution, proposal, personal | — |
| `--sentiment-min MIN` | Минимальный сентимент (-1..1) | — |
| `--sentiment-max MAX` | Максимальный сентимент (-1..1) | — |
| `--year YEAR` | Год отзыва | — |
| `--verbose` | Выводить полный текст чанка | false |
| `--output FILE` | Сохранить результаты в JSON | — |
| `--db-host` | Хост PostgreSQL | из настроек |
| `--db-port` | Порт PostgreSQL | из настроек |

### Примеры

```bash
# Простой поиск
python tools/evaluate_search.py --query "атмосфера на фестивале"

# С фильтром по типу
python tools/evaluate_search.py --query "проблемы с организацией" --type problem

# С подробным выводом
python tools/evaluate_search.py --query "музыка" --verbose --output results.json
```

### Вывод

```
Запрос: атмосфера на фестивале
Режим: analytics
Фильтры: {'year': 2025}
Всего найдено: 15
--------------------------------------------------------------------------------
1. score=0.9542 | praise   | sent=+0.80 | 42
    Атмосфера была невероятной...
    темы: атмосфера, друзья, праздник

2. score=0.8921 | problem  | sent=-0.30 | 123
    Немного шумно было в главном зале...
    темы: шум, размещение
```

### Структура JSON (при --output)

```json
{
  "query": "музыка",
  "mode": "analytics",
  "filters": {},
  "total_count": 15,
  "items": [
    {
      "rank": 1,
      "score": 0.9542,
      "chunk_type": "praise",
      "sentiment": 0.8,
      "text": "Атмосфера была невероятной...",
      "topics": ["атмосфера"],
      "feedback_id": 42
    }
  ]
}
```

### Подключение к тестовой БД

```bash
# Указать хост и порт
python tools/evaluate_search.py --query "тест" --db-host localhost:5433
```