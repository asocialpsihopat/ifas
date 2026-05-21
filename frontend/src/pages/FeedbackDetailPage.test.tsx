import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import FeedbackDetailPage from '../pages/FeedbackDetailPage';

const mockGetFeedbackDetail = vi.fn();

vi.mock('../api/feedbacks', () => ({
  getFeedbackDetail: (...args: unknown[]) => mockGetFeedbackDetail(...args),
  getConfigColors: vi.fn().mockResolvedValue({
    positive: '#22c55e',
    neutral: '#6b7280',
    negative: '#ef4444',
    labels: { positive: '😍', neutral: '😐', negative: '😡' },
  }),
}));

const renderWithProviders = (initialRoute: string) => {
  window.history.pushState({}, 'Test page', initialRoute);

  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
    },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/feedback/:id" element={<FeedbackDetailPage />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
};

describe('FeedbackDetailPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('показывает спиннер при загрузке', () => {
    mockGetFeedbackDetail.mockReturnValue(new Promise(() => {}));

    renderWithProviders('/feedback/42');
    expect(screen.getByText(/Загрузка отзыва/)).toBeInTheDocument();
  });

  it('отображает данные отзыва при успешной загрузке', async () => {
    mockGetFeedbackDetail.mockResolvedValue({
      id: 42,
      year: 2025,
      answered_at: '2025-03-15T10:30:00Z',
      is_processed: true,
      processing_stage: 'completed',
      age: '25-34',
      occupation: 'IT',
      position: 'Developer',
      first_time: true,
      willing_to_help: true,
      overall_sentiment: 0.75,
      headline: 'Отличный фестиваль',
      main_topics: ['музыка', 'атмосфера'],
      is_detailed: true,
      writing_style: 'развёрнутый',
      chunks_count: 5,
      response_length: 1200,
      answers: [
        {
          question_type: 'personal',
          question_text: 'Что такое «Бессонница» для вас?',
          answer_text: 'Это amazing событие',
          headline: 'Вайб',
          sentiment: 0.8,
          is_detailed: true,
          detailed_topics: ['атмосфера'],
        },
      ],
      chunks: [],
    });

    renderWithProviders('/feedback/42');

    await waitFor(() => {
      expect(screen.getByText('Отзыв #42')).toBeInTheDocument();
    });
    expect(screen.getByText('Отличный фестиваль')).toBeInTheDocument();
  });

  it('показывает сообщение когда отзыв не найден', async () => {
    const error = new Error('Not Found');
    (error as any).status = 404;
    mockGetFeedbackDetail.mockRejectedValue(error);

    renderWithProviders('/feedback/999');

    await waitFor(() => {
      expect(screen.getByText(/Отзыв с ID 999 не найден/)).toBeInTheDocument();
    });
  });

  it('показывает ошибку с кнопкой повтора', async () => {
    mockGetFeedbackDetail.mockRejectedValue(new Error('Server error'));

    renderWithProviders('/feedback/42');

    await waitFor(() => {
      expect(screen.getByText('Ошибка загрузки данных')).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Повторить/ })).toBeInTheDocument();
    });
  });
});
