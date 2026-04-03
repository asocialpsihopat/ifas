# DeepSeek Chunking Benchmark

Тестовый стенд для сравнения качества чанкинга различных моделей и провайдеров DeepSeek на OpenRouter.

## Использование

```bash
cd benchmark

# Установить API ключ
export OPENROUTER_API_KEY=sk-or-v1-your_key_here

# Запустить benchmark (с кэшированием - можно прерывать и продолжать)
python run_benchmark.py

# Принудительно перезапустить все тесты (игнорировать кэш)
python run_benchmark.py --force

# Перегенерировать HTML-отчёт из существующего кэша (без API вызовов)
python run_benchmark.py --regenerate-report

# Повторить только зафейленные запросы
python run_benchmark.py --retry-failed
```

## Структура

```
benchmark/
├── test_deepseek.py   # Основной скрипт тестирования
├── run_benchmark.py   # Точка входа
├── test_data.json    # Тестовые данные (3 отзыва)
├── requirements.txt  # Зависимости (нет внешних)
└── output/
    └── report.html   # Результат
```

## Тестируемые модели

### Non-reasoning (Chat)
- deepseek/deepseek-chat
- deepseek/deepseek-chat-v3.1
- deepseek/deepseek-chat-v3-0324
- deepseek/deepseek-v3.2
- deepseek/deepseek-v3.2-exp
- deepseek/deepseek-v3.1-terminus

### Reasoning
- deepseek/deepseek-r1
- deepseek/deepseek-r1-0528

## Тестируемые провайдеры

- auto (default routing)
- deepinfra
- together
- hyperbolic
- fireworks
- anyscale
- nators-ai
- instinct
- lepton
- mistral
- novita
- openrouter
- sambaNova
- tensorzero
- neon
- cerebras

## Метрики

Для каждой комбинации (модель + провайдер + отзыв) собираются:

- Количество chunks
- Типы chunks (vibe, praise, problem, solution, proposal)
- Тексты chunks
- Token usage (prompt, completion, total)
- Cost (raw из API + пересчитанный на 1K токенов)
- Duration (время выполнения запроса)
- Количество retries

## Retry логика

При возникновении ошибок или 0 chunks запрос автоматически повторяется:
- До 3 попыток
- Пауза 5 секунд между попытками
- Timeout увеличен до 180 секунд
- В случае 0 chunks - признак ошибки, требует retry

## Кэширование результатов

Результаты автоматически сохраняются в `output/results_cache.json`:
- Позволяет прерывать и продолжать benchmark без потери данных
- Успешные результаты пропускаются при повторном запуске
- Используйте `--force` для принудительного перезапуска всех тестов

## Логирование

Полное логирование всех запросов и ответов:
- `output/benchmark.log` - консольный лог (append mode)
- `output/logs/req_*.json` - полные запросы
- `output/logs/resp_*.json` - полные ответы
- `output/results_cache.json` - кэш результатов
- `output/report_failed.json` - список неудачных запросов

**Примечание:** Timeout и проблемы с сетью могут быть вызваны нестабильным локальным соединением, а не проблемами сервера.

## Формат отчёта

HTML-отчёт содержит:
1. Сводная статистика (всего тестов, время, retries, ошибки, стоимость)
2. Сводная таблица со всеми комбинациями
3. Детальный просмотр для каждой модели:
   - Chunks для каждого отзыва
   - Статистика по типам chunks
   - Стоимость, потребление токенов, время выполнения
