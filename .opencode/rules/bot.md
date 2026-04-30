# Правила для Telegram бота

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
   
   # Правильно
   text = escape_html(user_input)
   await message.answer(f"<b>{escape_html(topic_name)}</b>")
   
   # Неправильно (может вызвать ошибку "can't parse entities")
   await message.answer(f"<b>{topic_name}</b>")
   ```

3. **Определение наличия HTML в `send_long_message`**:
   - Используйте паттерн `r"<[a-zA-Z/]"` для определения реальных HTML-тегов
   - Не включайте `ParseMode.HTML` если текст содержит только символы `<` `>` без тегов

## Тестирование

1. **Mutation-resistant тесты**:
   - Тестируйте логику, а не пути
   - Покрывайте граничные случаи (пустые строки, спецсимволы)
   - Проверяйте изменения состояния

2. **Покрытие кода**:
   - Цель: 80%+ для критических модулей
   - Для `app/bot/handlers.py` текущее покрытие: 50.46%

## Обработка ошибок

1. **Shutdown handler**:
   - В Aiogram 3.x используйте `**kwargs` вместо конкретных аргументов
   - Пример: `async def on_shutdown(**kwargs) -> None:`

2. **Логирование**:
   - Используйте structlog
   - Добавляйте контекстную информацию (user_id, correlation_id)
