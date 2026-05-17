# Динамический батчинг

## Обзор

Система использует динамический батчинг для оптимизации обработки отзывов через LLM.

### CSV загрузка — FFD алгоритм
FFD (First-Fit Decreasing) группирует отзывы в батчи:
1. Сортируем отзывы по убыванию токенов
2. Жадно размещаем каждый в первый подходящий батч
3. «Кит» (отзыв > max_tokens) отправляется отдельным батчем

### Потоковая обработка — async Redis-буфер
Использует `redis.asyncio.Redis` (не блокирует event loop).

Для новых отзывов (не через CSV):
1. Оцениваем токены нового отзыва
2. `await accumulator.add_feedback(feedback_id, tokens)` — атомарная Lua-операция
   - Если total + new > limit: flush текущего буфера
   - Иначе: добавляем в буфер
3. Celery Beat задача `flush_batch_buffers` каждые 15 сек
   - `await accumulator.get_timed_out_buffers()` — async SCAN
   - Flush при превышении `batch_timeout_seconds`

**BatchAccumulator** — все методы async:
- `add_feedback()`, `flush_buffer()`, `get_buffer_info()`
- `get_timed_out_buffers()`, `flush_timed_out_buffers()`
- `get_all_buffer_keys()`, `clear_all_buffers()`

## Конфигурация

В `config/settings.yaml`:
```yaml
batch_processing:
  max_batch_tokens: 8000
  reserve_tokens_for_response: 6000
  batch_timeout_seconds: 30
  token_estimation_method: "tiktoken"
```

### Параметры
| Параметр | Значение | Описание |
|---|---|---|
| `max_batch_tokens` | 8000 | Макс. токенов в батче (overhead + тексты + reserve) |
| `reserve_tokens_for_response` | 6000 | Резерв для ответа LLM (completion tokens) |
| `batch_timeout_seconds` | 30 | Таймаут flush буфера |
| `token_estimation_method` | `tiktoken` | Метод подсчёта (tiktoken или chars) |

## Модули
- `app/llm/token_counter.py` — подсчёт токенов (tiktoken)
- `app/services/batch_batcher.py` — FFD-алгоритм
- `app/services/batch_accumulator.py` — Redis-буфер
- `app/workers/tasks.py` — интеграция с Celery

## Пример использования

```python
# CSV загрузка — автоматически использует FFD
process_csv_upload.delay(csv_content, year=2025)

# Потоковая обработка
from app.workers.tasks import add_feedback_to_buffer
add_feedback_to_buffer(feedback_id, answers)
```
