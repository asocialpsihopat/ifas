# UI Details — Интерфейс поиска чанков и просмотра отзывов

## Страница поиска чанков (SearchPage)

### Компонент SearchPage
- **URL**: `/search`
- **Stack**: React 19, TypeScript, TanStack Query, Tailwind CSS

### Поисковое поле
- Крупное поле по центру страницы
- Плейсхолдер: "Что вас интересует? Например, платные туалеты…"
- Кнопка "Найти" справа
- Сохранение запроса в URL: `?q=...`

### Фасетные фильтры
| Фильтр | Тип | Описание |
|--------|-----|----------|
| Тип чанка | Checkboxes | praise, problem, solution, proposal, personal |
| Сентимент | 2 ползунка | min (-1..1), max (-1..1), шаг 0.1 |
| Год | Dropdown | 2025, 2024, 2023, 2022 |

### Карточка чанка
- **Эmoji типа**: 👏 😡 🛠️ 💡 ✨
- **Sentiment**: badge с белым текстом, цвет фона по интерполяции сентимента
- **Текст**: первые 200 символов + "Развернуть"
- **Теги**: topic badges (кликабельные)
- **Feedback ID**: ссылка на `/feedback/:id`
- **Score**: релевантность (серый badge)

### Контекстный просмотр
- **Desktop**: tooltip/popup на hover
  - Загружает `answer_text` через `GET /api/feedbacks/{feedback_id}`
  - Выделяет чанк жирным (start_char/end_char)
- **Mobile**: аккордеон (tap → раскрытие)

### Пагинация
- reuse компонента `Pagination.tsx`
- Smart windowed pagination с ellipsis (1 ... 5 6 7 ... 50)
- Сохранение в URL: `?page=...&limit=...`

### Состояния
| Состояние | UI |
|-----------|-----|
| initial | поле ввода + "Введите запрос и нажмите Найти" |
| loading | спиннер |
| error | "Ошибка поиска" + кнопка "Повторить" |
| empty | "Ничего не найдено по вашему запросу" |
| results | карточки + пагинация |

### Адаптивная вёрстка
- **Desktop (≥768px)**: фильтры слева (sidebar), результаты справа
- **Mobile (<768px)**: фильтры сверху, затем результаты

### TanStack Query
- Ключ: `['search', q, filters, page, limit]`
- Параметры из URL: `q`, `type[]`, `sentiment_min`, `sentiment_max`, `year`

---

## Страница просмотра отзыва (FeedbackDetailPage)

### Компонент FeedbackDetailPage
- **URL**: `/feedback/:id`
- **Stack**: React 19, TypeScript, TanStack Query, Tailwind CSS
- **API**: `GET /api/feedbacks/{id}` → `FeedbackDetailResponse`

### Мета-информация (FeedbackMeta)
- ID, год, дата ответа (формат ru-RU), статус обработки
- Демография: возраст, сфера, должность, первый раз, готовность помочь
- overall_sentiment badge (интерполяция цветов из конфига) + headline
- main_topics badges, writing_style, is_detailed, chunks_count, response_length

### Секция «Ответы»
Для каждого answer:
- **Заголовок**: emoji + label типа + question_text курсивом
- **Текст ответа**:
  - Десктоп (≥1024px): ChunkHighlighter — подсветка чанков цветом сентимента
  - Мобильный (<1024px): ChunkAccordion — свёрнутый аккордеон с карточками чанков
- **Мета ответа**: sentiment badge + headline (если есть) + detailed_topics

### Контекстная подсветка чанков (ChunkHighlighter)
- Разбивает answer_text на сегменты по start_char/end_char чанков
- Подсвеченные участки: background-color = полупрозрачный цвет сентимента (rgba, 0.25)
- При hover — tooltip: тип (emoji+label), сентимент, теги
- Если start_char/end_char === null — подсветка не применяется
- Корректно обрабатывает пересекающиеся чанки

### Цвета чанков (utils/chunk.ts)
Синхронизированы с backend (app/utils/colors.py):
- **proposal**: всегда синий `#3b82f6`
- **solution**: всегда бирюзовый `#14b8a6`
- **personal**: всегда рыжий `#f97316`
- **praise/problem**: интерполяция по сентименту
  - -1.0 → красный `#ef4444`
  - 0.0 → серый `#6b7280`
  - +1.0 → зелёный `#22c55e`

### Состояния
| Состояние | UI |
|-----------|-----|
| loading | спиннер + "Загрузка отзыва..." |
| error | "Ошибка загрузки данных" + кнопка "Повторить" |
| not found (404) | "Отзыв с ID X не найден" |
| success | FeedbackMeta + секция ответов |

### TanStack Query
- Ключ: `['feedback', id]`

---

## Страница облака тем (TopicsPage)

### Компонент TopicsPage
- **URL**: `/topics`
- **Stack**: React 19, TypeScript, TanStack Query, Tailwind CSS, Radix UI
- **API**:
  - `GET /api/topics/cloud` → `TopicsCloudResponse`
  - `GET /api/chunks/by-topic` → `ChunksByTopicResponse`

### Режимы работы

#### Базовый режим (нет выбранных тегов)
- Отображается облако тем + таблица
- Все фильтры применяются к данным

#### Режим фильтрации по тегу (выбран хотя бы один тег)
- Верхняя часть: TagInput + вкладки «Облако» / «Таблица»
- Нижняя часть: карточки чанков для выбранных тем
- Облако/таблица показывают связанные темы (cooccurrence)

### Фильтры (TopicsFilters)
| Фильтр | Тип | По умолчанию |
|--------|-----|-------------|
| Год | Dropdown | 2025 |
| Типы чанков | Checkboxes | praise, problem, solution, proposal |
| Эмоция | Dual-thumb slider | -1.0..1.0 |

- Фильтры **sticky** при скролле (position: sticky)
- Все фильтры синхронизированы с URL search params

### Dual-thumb Sentiment Slider (SentimentRangeSlider)
- **Библиотека**: `@radix-ui/react-slider`
- **Градиент фона**: приглушённый (opacity 0.3), красный → серый → зелёный
- **Заполненная часть**: контрастный градиент между thumb
- **Emoji-метки** (фиксировано под слайдером):
  - 😡 — слева (отрицательный сентимент)
  - 😐 — середина (нейтральный)
  - 😍 — справа (положительный, со звёздами)
- **Значения**: цветные числа под emoji, интерполяция цвета по значению сентимента
- Цвета и emoji читаются из `config.sentiment`

### TagInput
- Input с автодополнением (dropdown с существующими темами)
- Выбранные теги → бейджи с крестиком (×)
- Кнопка «Очистить всё»
- Enter или клик → добавить тег
- Backspace на пустом input → удалить последний тег
- Клик на × → удалить тег

### Облако тегов (TopicCloud)
- Топ-100 тем из API (или связанных — в режиме фильтрации)
- **Размер шрифта**: линейная интерполяция 0.8rem → 2.5rem
- **Цвет текста**: интерполяция по median_sentiment
  - `> 0` → от серого к зелёному
  - `< 0` → от красного к серому
- **Font-weight**: 600 для тем > 70% от max_count
- Клик на тег → добавление тега в URL (без навигации)

### Таблица тем (TopicsTable)
- **Колонки**: Тема, Всего, Медиана, Praise, Problem, Solution, Proposal, Vibe
- **Сортировка**: по клику на заголовок (asc/desc toggle)
- **Пагинация**: 50 тем на страницу
- **Tooltip**: при hover на бейдж типа → медианный сентимент этого типа
- **Клик по строке/бейджу «Всего»** → добавить тег, сохранить типы
- **Клик по бейджу типа** → добавить тег, **заменить** типы на этот тип
- Скрытие колонок для невыбранных типов

### Карточки чанков (ChunkCard)
- **Header**: emoji типа + название типа + sentiment badge
- **Текст**: первые 200 символов + «Развернуть»
- **Теги**: topic badges
- **Ссылка**: «Отзыв #N» → `/feedback/:id`
- **Tooltip** (десктоп, у курсора):
  - Появляется рядом с курсором (справа/слева в зависимости от позиции)
  - answer_text с подсветкой чанка (жёлтый фон)
  - headline справа
  - detailed_topics badges
  - sentiment badge ответа
- **Группировка**: по feedback_id, внутри по position

### Drill-down логика

| Действие | Результат |
|----------|-----------|
| Клик на тег в облаке | Добавить тег в URL |
| Клик по строке в таблице | Добавить тег, сохранить типы |
| Клик по бейджу «Всего» | Добавить тег, сохранить типы |
| Клик по бейджу типа | Добавить тег, **заменить** типы на этот тип |
| Клик на × в TagInput | Удалить тег из URL |
| «Очистить всё» | Удалить все теги из URL |

### URL params
| Параметр | Пример | Описание |
|----------|--------|----------|
| `year` | `2025` | Год |
| `type` | `praise,problem` | Типы (мульти) |
| `sentiment_min` | `-0.5` | Мин. сентимент |
| `sentiment_max` | `0.5` | Макс. сентимент |
| `tag` | `туалеты,двери` | Выбранные теги (мульти) |
| `sort` | `topic` | Поле сортировки |
| `order` | `asc` | Направление сортировки |
| `page` | `2` | Страница |

### Адаптивная вёрстка
- **Desktop (≥1024px)**: фильтры слева (sticky), контент справа
- **Tablet (768–1023px)**: фильтры сверху, затем контент
- **Mobile (<768px)**: вертикальный layout, карточки в одну колонку

### Состояния
| Состояние | UI |
|-----------|-----|
| loading | спиннер + «Загрузка тем...» |
| error | «Ошибка загрузки тем» + «Повторить» |
| empty | «Нет тем, соответствующих фильтрам» |
| success (базовый) | фильтры + облако + таблица |
| success (с тегами) | TagInput + облако/таблица + карточки чанков |

### TanStack Query
- Ключ облака: `['topics-cloud', year, types, sentiment_min, sentiment_max, filter_topics]`
- Ключ чанков: `['chunks-by-topic', selectedTags, year, types, sentiment_min, sentiment_max, page]`

---

## Best Practices (Spring 2026)
- React 19 с StrictMode
- TypeScript (все типы)
- TanStack Query (useQuery)
- Адаптивная вёрстка (Tailwind)
- Accessibility (keyboard navigation)
- Цвета из конфига (не хардкодить)
