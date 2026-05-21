import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { BrowserRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import TopicsPage from '../pages/TopicsPage';

const mockGetTopicsCloud = vi.fn();
const mockGetConfig = vi.fn();
const mockGetChunksByTopic = vi.fn();

vi.mock('../api/feedbacks', () => ({
  getTopicsCloud: (...args: unknown[]) => mockGetTopicsCloud(...args),
  getConfig: (...args: unknown[]) => mockGetConfig(...args),
  getConfigColors: vi.fn().mockResolvedValue({
    positive: '#22c55e',
    neutral: '#6b7280',
    negative: '#ef4444',
    labels: { positive: '😍', neutral: '😐', negative: '😡' },
  }),
}));

vi.mock('../api/topics', () => ({
  getChunksByTopic: (...args: unknown[]) => mockGetChunksByTopic(...args),
}));

const mockTopics = [
  {
    topic: 'Организация',
    total_count: 50,
    median_sentiment: 0.7,
    counts_by_type: { praise: 30, problem: 10, solution: 5, proposal: 5, personal: 0 },
    median_sentiment_by_type: { praise: 0.5, problem: -0.3, solution: 0.1, proposal: 0.2, personal: null },
  },
  {
    topic: 'Питание',
    total_count: 30,
    median_sentiment: -0.3,
    counts_by_type: { praise: 5, problem: 20, solution: 3, proposal: 2, personal: 0 },
    median_sentiment_by_type: { praise: 0.3, problem: -0.4, solution: 0.0, proposal: -0.1, personal: null },
  },
  {
    topic: 'Музыка',
    total_count: 20,
    median_sentiment: 0.5,
    counts_by_type: { praise: 15, problem: 2, solution: 1, proposal: 2, personal: 0 },
    median_sentiment_by_type: { praise: 0.6, problem: -0.2, solution: 0.0, proposal: 0.1, personal: null },
  },
];

const MOCK_DEFAULT_YEAR = 2026;

const mockConfig = {
  sentiment: {
    positive: '#22c55e',
    neutral: '#6b7280',
    negative: '#ef4444',
    labels: {
      positive: '😍',
      neutral: '😐',
      negative: '😡',
    },
  },
  chunk_type_names: {
    praise: 'Похвала',
    problem: 'Проблема',
    solution: 'Решение',
    proposal: 'Предложение',
    personal: 'Личное',
  },
  chunk_type_emojis: {
    personal: '💖',
    praise: '👏',
    problem: '😡',
    solution: '🛠️',
    proposal: '💡',
  },
  default_year: MOCK_DEFAULT_YEAR,
};

const mockChunks = {
  total_count: 2,
  items: [
    {
      feedback_id: 100,
      min_sentiment: 0.8,
      max_sentiment: 0.8,
      chunks: [
        {
          id: 1,
          text: 'Отличная организация мероприятия',
          chunk_type: 'praise',
          sentiment: 0.8,
          topics: ['Организация'],
          feedback_id: 100,
          start_char: 0,
          end_char: 30,
          answer: {
            answer_text: 'Мне очень понравилась организация мероприятия',
            headline: 'Превосходно!',
            sentiment: 0.9,
            detailed_topics: ['Организация'],
          },
        },
      ],
    },
    {
      feedback_id: 101,
      min_sentiment: -0.6,
      max_sentiment: -0.6,
      chunks: [
        {
          id: 2,
          text: 'Длинные очереди в буфет',
          chunk_type: 'problem',
          sentiment: -0.6,
          topics: ['Питание'],
          feedback_id: 101,
          start_char: 0,
          end_char: 20,
          answer: {
            answer_text: 'Были длинные очереди в буфет, хотелось бы улучшить',
            headline: 'Очереди в буфет',
            sentiment: -0.5,
            detailed_topics: ['Питание'],
          },
        },
      ],
    },
  ],
};

function resetUrl(): void {
  const defaults = new URLSearchParams();
  defaults.set('year', String(MOCK_DEFAULT_YEAR));
  defaults.set('sentiment_min', '-1');
  defaults.set('sentiment_max', '1');
  ['personal', 'praise', 'problem', 'solution', 'proposal'].forEach(t => defaults.append('type', t));
  window.history.pushState({}, '', '/?' + defaults.toString());
}

const renderWithProviders = (component: React.ReactElement) => {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
    },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>{component}</BrowserRouter>
    </QueryClientProvider>
  );
};

describe('TopicsPage', () => {
  beforeEach(() => {
    resetUrl();
    vi.clearAllMocks();
    mockGetTopicsCloud.mockResolvedValue({ topics: mockTopics });
    mockGetConfig.mockResolvedValue(mockConfig);
    mockGetChunksByTopic.mockResolvedValue(mockChunks);
  });

  it('отображает заголовок страницы', () => {
    renderWithProviders(<TopicsPage />);
    expect(screen.getByRole('heading', { name: 'Темы' })).toBeInTheDocument();
  });

  it('показывает спиннер во время загрузки', () => {
    mockGetTopicsCloud.mockReturnValue(new Promise(() => {}));
    renderWithProviders(<TopicsPage />);
    expect(screen.getByText('Загрузка тем...')).toBeInTheDocument();
  });

  it('показывает ошибку с кнопкой повтора', async () => {
    mockGetTopicsCloud.mockRejectedValue(new Error('API Error'));
    renderWithProviders(<TopicsPage />);

    await waitFor(() => {
      expect(screen.getByText('Ошибка загрузки тем')).toBeInTheDocument();
      expect(screen.getByRole('button', { name: 'Повторить' })).toBeInTheDocument();
    });
  });

  it('отображает облако тем после загрузки', async () => {
    renderWithProviders(<TopicsPage />);

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Облако тем' })).toBeInTheDocument();
    });

    await waitFor(() => {
      const cloudButtons = screen.getAllByRole('button', { name: /Организация|Питание|Музыка/ });
      expect(cloudButtons.length).toBeGreaterThanOrEqual(3);
    });
  });

  it('отображает таблицу с данными', async () => {
    renderWithProviders(<TopicsPage />);

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Все темы' })).toBeInTheDocument();
    });

    await waitFor(() => {
      const rows = screen.getAllByRole('row');
      expect(rows.length).toBeGreaterThan(1);
    });
  });

  it('облако имеет правильные размеры шрифта', async () => {
    renderWithProviders(<TopicsPage />);

    await waitFor(() => {
      const buttons = screen.getAllByRole('button', { name: /Организация/ });
      const cloudButton = buttons[0];
      const fontSize = cloudButton.style.fontSize;
      expect(parseFloat(fontSize)).toBeGreaterThan(1);
    });
  });
});

describe('TopicsTable sorting', () => {
  beforeEach(() => {
    resetUrl();
    vi.clearAllMocks();
    mockGetTopicsCloud.mockResolvedValue({ topics: mockTopics });
    mockGetConfig.mockResolvedValue(mockConfig);
    mockGetChunksByTopic.mockResolvedValue(mockChunks);
  });

  it('сортировка по total_count по умолчанию (desc)', async () => {
    renderWithProviders(<TopicsPage />);

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Все темы' })).toBeInTheDocument();
    });

    await waitFor(() => {
      const rows = screen.getAllByRole('row');
      const dataRows = rows.slice(1);
      expect(dataRows[0]).toHaveTextContent('Организация');
    });
  });

  it('изменение сортировки по клику на заголовок', async () => {
    const user = userEvent.setup();
    renderWithProviders(<TopicsPage />);

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Все темы' })).toBeInTheDocument();
    });

    await waitFor(() => {
      const totalCountHeader = screen.getByRole('columnheader', { name: /Всего/ });
      expect(totalCountHeader).toBeInTheDocument();
    });

    const totalCountHeader = screen.getByRole('columnheader', { name: /Всего/ });
    await user.click(totalCountHeader);

    await waitFor(() => {
      const rows = screen.getAllByRole('row');
      const dataRows = rows.slice(1);
      expect(dataRows[0]).toHaveTextContent('Музыка');
    });
  });

  it('сортировка по теме', async () => {
    const user = userEvent.setup();
    renderWithProviders(<TopicsPage />);

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Все темы' })).toBeInTheDocument();
    });

    await waitFor(() => {
      const topicHeaders = screen.getAllByRole('columnheader').filter((h) => h.textContent?.includes('Тема'));
      expect(topicHeaders.length).toBeGreaterThan(0);
    });

    const topicHeaders = screen.getAllByRole('columnheader').filter((h) => h.textContent?.includes('Тема'));
    const topicHeader = topicHeaders[0];
    await user.click(topicHeader);

    expect(window.location.search).toContain('sort=topic');
  });
});

describe('TopicsFilters', () => {
  beforeEach(() => {
    resetUrl();
    vi.clearAllMocks();
    mockGetTopicsCloud.mockResolvedValue({ topics: mockTopics });
    mockGetConfig.mockResolvedValue(mockConfig);
    mockGetChunksByTopic.mockResolvedValue(mockChunks);
  });

  it('изменение года обновляет URL параметры', async () => {
    const user = userEvent.setup();
    renderWithProviders(<TopicsPage />);

    await waitFor(() => {
      expect(screen.getByText('Год')).toBeInTheDocument();
    });

    const yearSelect = screen.getByDisplayValue(String(MOCK_DEFAULT_YEAR));
    await user.selectOptions(yearSelect, '2024');

    expect(window.location.search).toContain('year=2024');
  });

  it('изменение типа чанка обновляет URL параметры', async () => {
    const user = userEvent.setup();
    renderWithProviders(<TopicsPage />);

    await waitFor(() => {
      expect(screen.getByText('Типы чанков')).toBeInTheDocument();
    });

    const personalCheckbox = screen
      .getAllByRole('checkbox')
      .find((cb) => cb.nextElementSibling?.textContent?.includes('Личное'));
    expect(personalCheckbox).toBeDefined();
    // personal is checked by default, clicking removes it
    if (personalCheckbox) await user.click(personalCheckbox);

    expect(window.location.search).not.toContain('type=personal');
  });

  it('устанавливает все типы чанков по умолчанию при пустом URL', async () => {
    window.history.pushState({}, '', '/');
    mockGetTopicsCloud.mockResolvedValue({ topics: mockTopics });
    renderWithProviders(<TopicsPage />);

    await waitFor(() => {
      expect(screen.getByText('Типы чанков')).toBeInTheDocument();
    });

    const url = new URLSearchParams(window.location.search);
    const types = url.getAll('type');
    expect(types).toEqual(['personal', 'praise', 'problem', 'solution', 'proposal']);
  });

  it('кнопка сброса фильтров', async () => {
    const user = userEvent.setup();
    renderWithProviders(<TopicsPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Сбросить фильтры' })).toBeInTheDocument();
    });

    const resetButton = screen.getByRole('button', { name: 'Сбросить фильтры' });
    await user.click(resetButton);

    expect(window.location.search).toContain(`year=${MOCK_DEFAULT_YEAR}`);
  });
});

describe('TopicsPage tag filter mode', () => {
  beforeEach(() => {
    resetUrl();
    vi.clearAllMocks();
    mockGetTopicsCloud.mockResolvedValue({ topics: mockTopics });
    mockGetConfig.mockResolvedValue(mockConfig);
    mockGetChunksByTopic.mockResolvedValue(mockChunks);
  });

  it('при выборе тега появляются чанки', async () => {
    const user = userEvent.setup();
    renderWithProviders(<TopicsPage />);

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Облако тем' })).toBeInTheDocument();
    });

    const topicButtons = screen.getAllByRole('button', { name: /Организация/ });
    expect(topicButtons.length).toBeGreaterThan(0);

    await user.click(topicButtons[0]);

    await waitFor(() => {
      expect(screen.getByText('Чанки по темам')).toBeInTheDocument();
    });
  });

  it('отображает элементы управления сортировкой', async () => {
    const user = userEvent.setup();
    renderWithProviders(<TopicsPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Организация/ })).toBeInTheDocument();
    });

    const topicButtons = screen.getAllByRole('button', { name: /Организация/ });
    await user.click(topicButtons[0]);

    await waitFor(() => {
      expect(screen.getByText('Сортировка:')).toBeInTheDocument();
      expect(screen.getByText('По сентименту')).toBeInTheDocument();
      expect(screen.getByText('По дате')).toBeInTheDocument();
    });
  });
});

describe('TopicsPage empty state', () => {
  beforeEach(() => {
    resetUrl();
    vi.clearAllMocks();
    mockGetTopicsCloud.mockResolvedValue({ topics: [] });
    mockGetConfig.mockResolvedValue(mockConfig);
    mockGetChunksByTopic.mockResolvedValue({ total_count: 0, items: [] });
  });

  it('показывает сообщение при пустом списке', async () => {
    renderWithProviders(<TopicsPage />);

    await waitFor(() => {
      expect(screen.getByText('Нет тем, соответствующих фильтрам')).toBeInTheDocument();
    });
  });
});
