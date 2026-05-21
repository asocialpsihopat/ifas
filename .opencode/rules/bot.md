# Правила для Telegram бота

## Архитектура

Бот — тонкий REST API клиент. Все данные получает через `BotAPIClient` (`app/bot/client.py`).
Нет прямого доступа к БД, Redis или LLM.

```
handlers.py → client.py (httpx, 3 retries) → REST API (/api/v1/)
```

## Создание клиента

`main.py` вызывает `init_client()` при старте, `close_client()` в `finally`.
Хендлеры получают клиент через `get_client()`.

```python
from app.bot.client import get_client, BotAPIError

client = get_client()
try:
    data = await client.get_feedback(feedback_id)
except BotAPIError as e:
    if e.status_code == 404:
        await message.answer("Не найдено")
```

## Методы BotAPIClient

| Метод | API endpoint | Возвращает |
|---|---|---|
| `get_feedback(id)` | `GET /api/v1/feedbacks/{id}` | dict с id, year, answers, chunks |
| `get_topics_summary(year, type, limit)` | `GET /api/v1/topics/cloud` | list[dict] (трансформирован для форматтера) |
| `get_chunks_by_topic(topic, type, limit)` | `GET /api/v1/chunks/by-topic` | dict с chunks, total_count, unique_feedbacks |
| `search(query, limit)` | `GET /api/v1/search?q=` | dict с items, total_count |

## Безопасный вывод текста (HTML)

При отправке сообщений через Telegram бота с `ParseMode.HTML`:

1. **Всегда экранируйте пользовательский текст** перед вставкой в HTML:
   - Названия тем
   - Текст чанков
   - Ответы пользователей на вопросы
   - Любой текст из базы данных

2. **Используйте функцию `escape_html(text: str) -> str`** из `app/bot/handlers.py`:
   ```python
   from app.bot.handlers import escape_html
   
   text = escape_html(user_input)
   await message.answer(f"<b>{escape_html(topic_name)}</b>")
   ```

3. **Определение наличия HTML в `send_long_message`**:
   - Используйте паттерн `r"<[a-zA-Z/]"` для определения реальных HTML-тегов
   - Не включайте `ParseMode.HTML` если текст содержит только символы `<` `>` без тегов

## Команды

| Команда | Хендлер | Описание |
|---|---|---|
| `/start` | `cmd_start` | Приветствие |
| `/help` | `cmd_help` | Справка |
| `/feedback_<id>` | `cmd_feedback_underscore` | Отзыв по ID (ссылка) |
| `/feedback <id>` | `cmd_feedback_space` | Отзыв по ID (вручную) |
| `/topics` | `cmd_topics` | Все темы |
| `/topics_praise` | `cmd_topic_praises` | Темы в похвале |
| `/topics_problem` | `cmd_topic_problems` | Темы в проблемах |
| `/topics_proposal` | `cmd_topic_proposals` | Темы в предложениях |
| `/topics_solution` | `cmd_topic_solutions` | Темы в решениях |
| `/topics_personal` | `cmd_topics_personal` | Темы: личное |
| `/topic <name> [type]` | `cmd_topic` | Детали темы |
| `/search <query>` | `cmd_search` | Поиск по чанкам |

## Обработка ошибок API

Все ошибки API приходят как `BotAPIError` с атрибутами:
- `message`: человекочитаемое описание (`not_found`, `unavailable`, `connection_error`)
- `status_code`: HTTP-статус (404, 502, 504, или None)
- `body`: тело ответа (если есть)

Каждый хендлер должен обрабатывать `BotAPIError` и показывать понятное сообщение пользователю.

## Тестирование

1. **Mutation-resistant тесты**:
   - Тестируйте логику, а не пути
   - Покрывайте граничные случаи (пустые строки, спецсимволы)
   - Проверяйте изменения состояния

2. **Моки**: все хендлеры тестируются через `patch("app.bot.handlers.get_client")`
   - `test_bot_formatters.py` — 46 тестов форматтеров и хендлеров
   - `test_bot_client.py` — 22 теста BotAPIClient (ответы, ошибки, retry)

## Логирование

- Используйте structlog
- Добавляйте контекстную информацию (user_id, correlation_id)
