# Architecture Decisions

This file documents key architectural decisions made during development.
New decisions should be added with date, context, decision, and consequences.

## Как документировать решения

Для каждого решения использовать формат:
- **Дата**: YYYY-MM-DD
- **Контекст**: Что рассматривалось
- **Решение**: Что выбрали
- **Последствия**: Что это означает для проекта

---

## Decisions Log

### AD-001: Static Analysis Configuration (Minimal vs Strict)

- **Дата**: 2026-03-05
- **Контекст**: Требовалось настроить статический анализ (ruff, mypy, pre-commit)
- **Решение**: Использовать минимальную конфигурацию mypy без strict mode
- **Последствия**: 
  - ✅ Код быстро приведен в соответствие с базовыми правилами
  - ⚠️ ~25 mypy ошибок отложены до будущего рефакторинга
  - 📝 Задача добавлена в FUTURE_PLANS.md

### AD-002: Test Coverage Strategy

- **Дата**: 2026-03-05
- **Контекст**: Требовалось достичь 80% покрытия тестами
- **Решение**: Сосредоточиться на ключевых модулях (core, repositories, services), отложить сложные для тестирования (Celery tasks, Telegram bot handlers)
- **Последствия**:
  - ✅ Текущее покрытие: 69%
  - ⚠️ Workers и bot требуют рефакторинга для удобного тестирования
  - 📝 Workers используют `asyncio.run()` внутри синхронных функций - сложно мокать

### AD-003: Mutation-Resistant Testing

- **Дата**: 2026-03-05
- **Контекст**: Требование к качеству тестов для будущего mutation testing
- **Решение**: Писать тесты с учетом mutation resistance: тестировать логику, а не реализацию; проверять граничные случаи; изолировать тесты
- **Последствия**:
  - ✅ Добавлены тесты edge cases в repositories, llm_services
  - ✅ Добавлены тесты на None handling
  - 📝 Mutation testing (mutmut) добавлен в FUTURE_PLANS.md

### AD-004: Code Language

- **Дата**: 2026-03-03
- **Контекст**: Проект для русскоязычной команды (организаторы фестиваля)
- **Решение**: Все комментарии, docstrings, пользовательская документация на русском языке
- **Последствия**:
  - ✅ Код и документация на русском
  - ⚠️ Английские технические термины сохраняются где уместно

---

## Pending Decisions

- [ ] **AD-005**: Celery tasks architecture - текущая реализация с `asyncio.run()` внутри синхронных функций затрудняет тестирование. Рассмотреть рефакторинг на чистые async функции или улучшенные моки.
- [ ] **AD-006**: Telegram bot state management - текущая реализация использует aiogram FSM. Проверить соответствие best practices 2026.
- [ ] **AD-007**: Database session management - использовать session per request или явные транзакции?
