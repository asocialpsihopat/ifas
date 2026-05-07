import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { BrowserRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import TopicsPage from '../pages/TopicsPage';

const mockGetTopicsCloud = vi.fn();
const mockGetConfig = vi.fn();

vi.mock('../api/feedbacks', () => ({
  getTopicsCloud: (...args: unknown[]) => mockGetTopicsCloud(...args),
  getConfig: (...args: unknown[]) => mockGetConfig(...args),
  getConfigColors: vi.fn().mockResolvedValue({
    sentiment: { positive: '#22c55e', neutral: '#6b7280', negative: '#ef4444' },
  }),
}));

const mockTopics = [
  {
    topic: 'Организация',
    total_count: 50,
    median_sentiment: 0.7,
    counts_by_type: { praise: 30, problem: 10, solution: 5, proposal: 5, vibe: 0 },
    median_sentiment_by_type: { praise: 0.5, problem: -0.3, solution: 0.1, proposal: 0.2, vibe: null },
  },
  {
    topic: 'Питание',
    total_count: 30,
    median_sentiment: -0.3,
    counts_by_type: { praise: 5, problem: 20, solution: 3, proposal: 2, vibe: 0 },
    median_sentiment_by_type: { praise: 0.3, problem: -0.4, solution: 0.0, proposal: -0.1, vibe: null },
  },
  {
    topic: 'Музыка',
    total_count: 20,
    median_sentiment: 0.5,
    counts_by_type: { praise: 15, problem: 2, solution: 1, proposal: 2, vibe: 0 },
    median_sentiment_by_type: { praise: 0.6, problem: -0.2, solution: 0.0, proposal: 0.1, vibe: null },
  },
];

const renderWithProviders = (component: React.ReactElement) => {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
    },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        {component}
      </BrowserRouter>
    </QueryClientProvider>
  );
};

describe('TopicsPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockGetTopicsCloud.mockResolvedValue({ topics: mockTopics });
    mockGetConfig.mockResolvedValue({
      sentiment: { positive: '#22c55e', neutral: '#6b7280', negative: '#ef4444' },
      chunk_type_names: {
        praise: 'Похвала',
        problem: 'Проблема',
        solution: 'Решение',
        proposal: 'Предложение',
        vibe: 'Атмосфера',
      },
    });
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

    const cloudButtons = screen.getAllByRole('button', { name: /Организация|Питание|Музыка/ });
    expect(cloudButtons.length).toBeGreaterThanOrEqual(3);
  });

  it('отображает таблицу с данными', async () => {
    renderWithProviders(<TopicsPage />);

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Все темы' })).toBeInTheDocument();
    });

    const rows = screen.getAllByRole('row');
    expect(rows.length).toBeGreaterThan(1);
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
    vi.clearAllMocks();
    mockGetTopicsCloud.mockResolvedValue({ topics: mockTopics });
    mockGetConfig.mockResolvedValue({
      sentiment: { positive: '#22c55e', neutral: '#6b7280', negative: '#ef4444' },
      chunk_type_names: {
        praise: 'Похвала',
        problem: 'Проблема',
        solution: 'Решение',
        proposal: 'Предложение',
        vibe: 'Атмосфера',
      },
    });
  });

  it('сортировка по total_count по умолчанию (desc)', async () => {
    renderWithProviders(<TopicsPage />);

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Все темы' })).toBeInTheDocument();
    });

    const rows = screen.getAllByRole('row');
    const dataRows = rows.slice(1);
    expect(dataRows[0]).toHaveTextContent('Организация');
  });

  it('изменение сортировки по клику на заголовок', async () => {
    const user = userEvent.setup();
    renderWithProviders(<TopicsPage />);

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Все темы' })).toBeInTheDocument();
    });

    const totalCountHeader = screen.getByRole('columnheader', { name: /Всего/ });
    await user.click(totalCountHeader);

    const rows = screen.getAllByRole('row');
    const dataRows = rows.slice(1);
    expect(dataRows[0]).toHaveTextContent('Музыка');
  });

  it('сортировка по теме', async () => {
    const user = userEvent.setup();
    renderWithProviders(<TopicsPage />);

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Все темы' })).toBeInTheDocument();
    });

    const topicHeaders = screen.getAllByRole('columnheader').filter(h => h.textContent?.includes('Тема'));
    expect(topicHeaders.length).toBeGreaterThan(0);
    
    const topicHeader = topicHeaders[0];
    await user.click(topicHeader);

    expect(window.location.search).toContain('sort=topic');
  });
});

describe('TopicsFilters', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockGetTopicsCloud.mockResolvedValue({ topics: mockTopics });
    mockGetConfig.mockResolvedValue({
      sentiment: { positive: '#22c55e', neutral: '#6b7280', negative: '#ef4444' },
      chunk_type_names: {
        praise: 'Похвала',
        problem: 'Проблема',
        solution: 'Решение',
        proposal: 'Предложение',
        vibe: 'Атмосфера',
      },
    });
  });

  it('изменение года обновляет URL параметры', async () => {
    const user = userEvent.setup();
    renderWithProviders(<TopicsPage />);

    await waitFor(() => {
      expect(screen.getByText('Год')).toBeInTheDocument();
    });

    const yearSelect = screen.getByDisplayValue('2025');
    await user.selectOptions(yearSelect, '2024');

    expect(window.location.search).toContain('year=2024');
  });

  it('изменение типа чанка обновляет URL параметры', async () => {
    const user = userEvent.setup();
    renderWithProviders(<TopicsPage />);

    await waitFor(() => {
      expect(screen.getByText('Типы чанков')).toBeInTheDocument();
    });

    const vibeCheckbox = screen.getAllByRole('checkbox').find(cb => cb.nextElementSibling?.textContent === 'Атмосфера');
    expect(vibeCheckbox).toBeDefined();
    if (vibeCheckbox) await user.click(vibeCheckbox);

    expect(window.location.search).toContain('type=vibe');
  });

  it('кнопка сброса фильтров', async () => {
    const user = userEvent.setup();
    renderWithProviders(<TopicsPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Сбросить фильтры' })).toBeInTheDocument();
    });

    const resetButton = screen.getByRole('button', { name: 'Сбросить фильтры' });
    await user.click(resetButton);

    expect(window.location.search).toContain('year=2025');
  });
});

describe('TopicsPage empty state', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockGetTopicsCloud.mockResolvedValue({ topics: [] });
    mockGetConfig.mockResolvedValue({
      sentiment: { positive: '#22c55e', neutral: '#6b7280', negative: '#ef4444' },
      chunk_type_names: {
        praise: 'Похвала',
        problem: 'Проблема',
        solution: 'Решение',
        proposal: 'Предложение',
        vibe: 'Атмосфера',
      },
    });
  });

  it('показывает сообщение при пустом списке', async () => {
    renderWithProviders(<TopicsPage />);

    await waitFor(() => {
      expect(screen.getByText('Нет тем, соответствующих фильтрам')).toBeInTheDocument();
    });
  });
});
