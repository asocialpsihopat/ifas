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
| Тип чанка | Checkboxes | praise, problem, solution, proposal, vibe |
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
- **vibe**: всегда рыжий `#f97316`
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
- **Stack**: React 19, TypeScript, TanStack Query, Tailwind CSS
- **API**: `GET /api/topics/cloud` → `TopicsCloudResponse`

### Фильтры (TopicsFilters)
| Фильтр | Тип | По умолчанию |
|--------|-----|-------------|
| Год | Dropdown + «Все года» | 2025 |
| Типы чанков | Checkboxes | praise, problem, solution, proposal (vibe выключен) |

- Фильтры синхронизированы с URL search params
- Кнопка «Сбросить фильтры» восстанавливает значения по умолчанию

### Облако тегов (TopicCloud)
- Топ-100 тем из API
- **Размер шрифта**: линейная интерполяция от `0.8rem` (min_count) до `2.5rem` (max_count)
  - Формула: `fontSize = MIN_FONT + ((count - minCount) / (maxCount - minCount)) * (MAX_FONT - MIN_FONT)`
  - Если все count одинаковы — средний размер `(MIN_FONT + MAX_FONT) / 2`
- **Цвет текста**: интерполяция через `useSentimentColor` hook (та же логика, что и FeedbackCard)
  - `median_sentiment > 0` → от серого к зелёному
  - `median_sentiment < 0` → от красного к серому
  - `median_sentiment = 0` или `null` → серый (neutral)
- **Font-weight**: 600 для тем с count > 70% от max_count, иначе 400
- Клик на тег → `navigate('/search?q=' + encodeURIComponent(topic))`
- Flex-wrap layout, центрирование

### Таблица тем (TopicsTable)
- **Колонки**: Тема, Всего, Сентимент, Praise, Problem, Solution, Proposal, Vibe
- **Сортировка**: по клику на заголовок (asc/desc toggle), стрелки-индикаторы ↑↓↕
- **Пагинация**: 50 тем на страницу, компонент Pagination
- **Числовые ячейки**: цветные бэйджы (серый для count, цветной для sentiment)
- Клик по строке → `/search?q=<название темы>`

### Drill-down
- Клик на тему в облаке или таблице → переход на `/search?q=<название темы>`
- На странице поиска тема используется как поисковый запрос

### Адаптивная вёрстка
- **Десктоп (≥1024px)**: фильтры сверху, облако слева + таблица справа (grid `1fr 1.5fr`)
- **Планшет (768–1023px)**: всё вертикально, фильтры → облако → таблица
- **Смартфон (<768px)**: компактное облако, таблица с горизонтальным скроллом (`overflow-x-auto`)

### Состояния
| Состояние | UI |
|-----------|-----|
| loading | спиннер + «Загрузка тем...» |
| error | «Ошибка загрузки тем» + кнопка «Повторить» |
| empty | «Нет тем, соответствующих фильтрам» |
| success | фильтры + облако + таблица |

### TanStack Query
- Ключ: `['topics-cloud', year, types]`
- Параметры из URL: `year`, `type[]`

---

## Best Practices (Spring 2026)
- React 19 с StrictMode
- TypeScript (все типы)
- TanStack Query (useQuery)
- Адаптивная вёрстка (Tailwind)
- Accessibility (keyboard navigation)
- Цвета из конфига (не хардкодить)
